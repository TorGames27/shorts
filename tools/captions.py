"""Caption-style renderer: big centred subtitles (2-4 words at a time) synced to an optional narration,
animated topic icon behind, beat-synced music underneath. Used by make_short.py (default style)."""
import os, re, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import make_short as M

W, H, FPS = M.W, M.H, M.FPS

# ---------------- narration (Piper TTS, available in GitHub Actions) ----------------
def _dur(wav):
    with wave.open(wav) as w: return w.getnframes() / w.getframerate()

VOICE = None   # set per video by render() from spec["voice"]
LAST_WORDS = []   # [(start_s, end_s, text)] word timings of the last narration (edge only)

def _edge(text, voice, rate, mp3):
    import asyncio, edge_tts
    async def go():
        try: c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        except TypeError: c = edge_tts.Communicate(text, voice, rate=rate)
        ws = []
        with open(mp3, "wb") as f:
            async for ch in c.stream():
                if ch["type"] == "audio": f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    ws.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
        return ws
    return asyncio.run(go())

_LEX = None
def lex_word(tok):
    """Pronunciation for Spanish voices: 'Orange,' -> 'Órench,' (keeps punctuation)."""
    global _LEX
    if _LEX is None:
        import json
        try: _LEX = {k: v for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lexicon.json"))).items() if not k.startswith("_")}
        except Exception: _LEX = {}
    m = re.match(r"^([¿¡(\"«']*)(.*?)([.,;:!?)\"»'…]*)$", tok)
    pre, core, post = m.groups() if m else ("", tok, "")
    rep = _LEX.get(core) or _LEX.get(core.lower()) if core else None
    return pre + rep.replace(" ", "-") + post if rep else tok

def spanish_voice():
    v = VOICE or os.environ.get("TTS_VOICE", "es-ES-AlvaroNeural")
    return v.startswith("es-")

def speakable(text):
    return " ".join(lex_word(t) for t in text.split()) if spanish_voice() else text


# ---------------- entonación de preguntas ----------------
# Las voces neuronales leen las preguntas de sí/no ("¿Tú sabías que...?") con el tono CAYENDO al final,
# como una afirmación. Aquí: 1) se añade el "¿" si falta; 2) en las preguntas de sí/no se sube el tono
# de la última palabra (rampa con rubberband, conservando el timbre). Las preguntas con qué/cómo/cuál...
# se dejan como están: en español esas bajan de forma natural.
WH = {"qué", "cómo", "cuál", "cuáles", "quién", "quiénes", "dónde", "adónde", "cuándo", "cuánto", "cuánta", "cuántos", "cuántas"}

def fix_questions(text):
    """Añade el ¿ inicial a las preguntas que no lo llevan."""
    parts = re.split(r"(?<=[.!?…])\s+", text.strip())
    out = []
    for p in parts:
        if p.endswith("?") and "¿" not in p:
            m = re.match(r"^(\W*)(.*)$", p); p = m.group(1) + "¿" + m.group(2)
        out.append(p)
    return " ".join(out)

def _yesno_last_tokens(text):
    """Índices (en text.split()) de la última palabra de cada pregunta de sí/no."""
    toks, res, q_start = text.split(), [], None
    for i, t in enumerate(toks):
        if "¿" in t: q_start = i
        if t.endswith("?") and q_start is not None:
            words = {norm(w) for w in toks[q_start:i + 1]}
            if not any(norm(w) in words for w in WH): res.append(i)
            q_start = None
    return res

def _align(text, bounds):
    """Para cada token de text, el índice de su WordBoundary (o None)."""
    toks = text.split(); idx, j = [None] * len(toks), 0
    for b, (st, en, txt) in enumerate(bounds):
        nb = norm(txt)
        if not nb: continue
        for k in range(j, min(j + 4, len(toks))):
            nt = norm(toks[k])
            if nt and (nt.startswith(nb) or nb.startswith(nt)):
                if idx[k] is None: idx[k] = b
                j = k + 1 if nt == nb or len(nb) >= len(nt) else k; break
    return idx

def question_rise(wav, text, bounds, amount=None):
    """Sube el tono al final de las preguntas de sí/no. Si algo falla, deja el audio como estaba."""
    amount = float(os.environ.get("TTS_QRISE", "0.45")) if amount is None else amount
    if amount <= 0 or not bounds: return
    last = _yesno_last_tokens(text)
    if not last: return
    idx = _align(text, bounds); cmds = []
    for k in last:
        b = idx[k] if k < len(idx) else None
        if b is None: continue
        st, en = bounds[b][0], bounds[b][1]
        if en - st < .3 and b > 0: st = bounds[b - 1][0]     # palabra corta: la rampa empieza en la anterior
        en += .06
        for s in range(13):
            x = s / 12; cmds.append(f"{st + (en - st) * x:.3f} rubberband pitch {1 + amount * x ** 1.3:.3f};")
        cmds.append(f"{en + .04:.3f} rubberband pitch 1.0;")
    if not cmds: return
    cf, tmp = wav + ".cmd", wav + ".q.wav"
    open(cf, "w").write("\n".join(cmds))
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af",
                        f"asendcmd=f={cf},rubberband=pitch=1:formant=preserved:pitchq=quality", tmp], capture_output=True)
    if r.returncode == 0 and os.path.exists(tmp) and abs(_dur(tmp) - _dur(wav)) < .05: os.replace(tmp, wav)
    else: print("question_rise skipped:", r.stderr[-300:])

def tts(text, out_wav):
    """Narrate text into out_wav. Engine from env TTS_ENGINE: edge | kokoro | piper.
    Returns duration in s, or None if no engine is available (video is then made without voice)."""
    global LAST_WORDS; LAST_WORDS = []
    eng = os.environ.get("TTS_ENGINE", "piper")
    try:
        if eng == "edge":
            mp3 = out_wav + ".mp3"; text = fix_questions(text)
            LAST_WORDS = _edge(speakable(text), VOICE or os.environ.get("TTS_VOICE", "es-ES-AlvaroNeural"),
                               os.environ.get("TTS_RATE", "+0%"), mp3)
            if not os.path.exists(mp3) or os.path.getsize(mp3) == 0: return None
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ar", "44100", "-ac", "1", out_wav], check=True)
            question_rise(out_wav, speakable(text), LAST_WORDS)
            return _dur(out_wav)
        if eng == "kokoro":
            from kokoro import KPipeline
            import soundfile as sf
            global _KP
            if "_KP" not in globals(): _KP = KPipeline(lang_code="e")
            audio = [a for _, _, a in _KP(text, voice=os.environ.get("TTS_VOICE", "em_alex"),
                                           speed=float(os.environ.get("TTS_SPEED", "1.05")))]
            if not audio: return None
            sf.write(out_wav, np.concatenate([np.asarray(a) for a in audio]), 24000)
            return _dur(out_wav)
        model = os.environ.get("PIPER_MODEL")
        if not model or not os.path.exists(model): return None
        r = subprocess.run(["piper", "--model", model, "--output_file", out_wav, "--length_scale",
                            os.environ.get("PIPER_SPEED", "0.92"), "--sentence_silence", "0.15"],
                           input=text.encode(), capture_output=True)
        if r.returncode != 0 or not os.path.exists(out_wav): return None
        return _dur(out_wav)
    except Exception as e:
        print("TTS error:", e); return None

def clean(text): return re.sub(r"\*", "", text)

def norm(w): return re.sub(r"[^0-9a-záéíóúüñ]", "", w.lower())

def timed_subtitles(say, bounds, hl_words):
    """Subtitles = exactly the narrated words, each with its real start time.
    Returns (chunks, times): chunks of (word, highlighted, colour) and the start time of each chunk."""
    toks, j, words = say.split(), 0, []
    mtoks = speakable(say).split() if len(speakable(say).split()) == len(toks) else toks
    for st, en, txt in bounds:
        nb, disp = norm(txt), txt
        for k in range(j, min(j + 4, len(toks))):
            nt = norm(mtoks[k])
            if nt and (nt.startswith(nb) or nb.startswith(nt)):
                disp, j = toks[k], k + 1; break
        words.append((st, disp))
    chunks, times, cur, cur_t = [], [], [], 0
    for st, w in words:
        if not cur: cur_t = st
        cur.append((w, norm(w) in hl_words, M.C["white"]))
        if len(cur) >= 3 or sum(len(x[0]) + 1 for x in cur) > 17 or w[-1] in ".?!,:;…":
            chunks.append(cur); times.append(cur_t); cur = []
    if cur: chunks.append(cur); times.append(cur_t)
    return chunks, times

# ---------------- chunking ----------------
def scene_words(scene):
    ws = []
    for text, size, col in scene["lines"]:
        for w, hl, glued in M.tokens(text):
            if glued and ws: ws[-1] = (ws[-1][0] + w, ws[-1][1] or hl, ws[-1][2])
            else: ws.append((w, hl, M.C[col] if col not in ("white", "grey") else M.C["white"]))
    return ws

def chunks_of(words, max_words=3, max_chars=16):
    """Split into 2-3 word subtitles; highlighted phrases (*data center*) stay together."""
    groups = []
    for w in words:
        if groups and w[1] and groups[-1][-1][1] and groups[-1][-1][0][-1] not in ".?!,:…": groups[-1].append(w)
        else: groups.append([w])
    out, cur = [], []
    for g in groups:
        if cur and (len(cur) + len(g) > max_words or sum(len(x[0]) + 1 for x in cur + g) > max_chars + 2):
            out.append(cur); cur = []
        cur += g
        if cur[-1][0][-1] in ".?!,:…": out.append(cur); cur = []
    if cur: out.append(cur)
    return out

# ---------------- topic icons ----------------
def pick_icon(scene):
    if scene.get("icon"): return scene["icon"]
    t = " ".join(l[0] for l in scene["lines"]).lower() + " " + scene.get("pill", "").lower()
    for key, words in [("satellite", ["satél", "starlink", "órbita", "espacio"]),
                       ("chip", ["chip", "semicon", "nvidia", "gpu", "procesador", "tsmc"]),
                       ("lock", ["ciber", "hack", "ataque", "seguridad", "ransom", "brecha", "cuántic"]),
                       ("cloud", ["cloud", "nube", "data center", "centro de datos", "hiperescal"]),
                       ("antenna", ["5g", "6g", "antena", "red", "operador", "espectro", "fibra", "móvil"])]:
        if any(w in t for w in words): return key
    return "globe"

def draw_icon(d, kind, cx, cy, s, col, t):
    w = max(6, int(s * 0.06))
    if kind == "antenna":
        d.line((cx, cy - s * .2, cx, cy + s * .6), fill=col, width=w)
        d.polygon([(cx - s * .35, cy + s * .9), (cx + s * .35, cy + s * .9), (cx, cy)], outline=col, width=w)
        for i in range(3):
            r = s * (0.35 + 0.3 * i + 0.1 * ((t * 1.5) % 1))
            d.arc((cx - r, cy - s * .2 - r, cx + r, cy - s * .2 + r), 205, 335, fill=col, width=w)
    elif kind == "chip":
        a = s * .55; d.rounded_rectangle((cx - a, cy - a, cx + a, cy + a), int(s * .08), outline=col, width=w)
        d.rectangle((cx - a * .45, cy - a * .45, cx + a * .45, cy + a * .45), outline=col, width=w)
        for k in range(-2, 3):
            o = k * a * .38
            for x0, y0, x1, y1 in [(cx + o, cy - a, cx + o, cy - a - s * .2), (cx + o, cy + a, cx + o, cy + a + s * .2),
                                   (cx - a, cy + o, cx - a - s * .2, cy + o), (cx + a, cy + o, cx + a + s * .2, cy + o)]:
                d.line((x0, y0, x1, y1), fill=col, width=w)
    elif kind == "satellite":
        ang = t * 0.6; dx, dy = np.cos(ang) * s * .15, np.sin(ang) * s * .15
        d.rectangle((cx - s * .18 + dx, cy - s * .18 + dy, cx + s * .18 + dx, cy + s * .18 + dy), outline=col, width=w)
        d.rectangle((cx - s * .85 + dx, cy - s * .12 + dy, cx - s * .25 + dx, cy + s * .12 + dy), outline=col, width=w)
        d.rectangle((cx + s * .25 + dx, cy - s * .12 + dy, cx + s * .85 + dx, cy + s * .12 + dy), outline=col, width=w)
        d.ellipse((cx - s * 1.2, cy - s * .45, cx + s * 1.2, cy + s * .45), outline=col, width=max(3, w // 2))
    elif kind == "lock":
        d.rounded_rectangle((cx - s * .5, cy - s * .05, cx + s * .5, cy + s * .75), int(s * .1), outline=col, width=w)
        d.arc((cx - s * .32, cy - s * .55, cx + s * .32, cy + s * .2), 180, 360, fill=col, width=w)
        d.ellipse((cx - s * .08, cy + s * .2, cx + s * .08, cy + s * .36), fill=col)
    elif kind == "cloud":
        for bx, by, r in [(-.35, .1, .3), (0, -.12, .42), (.38, .08, .32)]:
            d.ellipse((cx + (bx - r) * s, cy + (by - r) * s, cx + (bx + r) * s, cy + (by + r) * s), outline=col, width=w)
        d.line((cx - s * .65, cy + s * .4, cx + s * .7, cy + s * .4), fill=col, width=w)
    else:  # globe
        r = s * .7; d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=w)
        ph = (t * 0.4) % 1
        for k in range(3):
            rx = r * abs(np.cos(np.pi * (ph + k / 3)))
            d.ellipse((cx - rx, cy - r, cx + rx, cy + r), outline=col, width=max(3, w // 2))
        for yy in (-.45, 0, .45): d.line((cx - r * np.sqrt(1 - yy * yy), cy + yy * r, cx + r * np.sqrt(1 - yy * yy), cy + yy * r), fill=col, width=max(3, w // 2))

# ---------------- drawing a chunk ----------------
def fit_font(d, words, size0):
    for size in range(size0, 60, -6):
        f = M.font("Black", size); sp = d.textlength(" ", font=f)
        widths = [d.textlength(w[0], font=f) for w in words]
        lines, cur, cw = [], [], 0
        for w, ww in zip(words, widths):
            if cur and cw + sp + ww > W - 140: lines.append(cur); cur, cw = [], 0
            cur.append((w, ww)); cw += (sp if len(cur) > 1 else 0) + ww
        if cur: lines.append(cur)
        if len(lines) <= 2: return f, sp, lines
    return f, sp, lines

def draw_chunk(lay, words, k, accent, cy=0.47):
    d = ImageDraw.Draw(lay)
    f0, sp, lines = fit_font(d, words, 132)
    s = 0.6 + 0.4 * M.back_out(k, 2.8)
    f = M.font("Black", f0.size * s); sp *= s
    lh = f.size * 1.12; y = H * cy - lh * len(lines) / 2
    for ln in lines:
        tw = sum(ww * s for _, ww in ln) + sp * (len(ln) - 1); x = W / 2 - tw / 2
        for (w, ww) in ln:
            col = accent if w[1] else w[2]
            d.text((x, y), w[0], font=f, fill=col, stroke_width=max(4, int(f.size * .07)), stroke_fill=M.NIGHT)
            x += ww * s + sp
        y += lh

def render(spec, outp):
    global VOICE; VOICE = spec.get("voice")
    seed = int(spec.get("seed", 0)); rng = np.random.default_rng(seed)
    tmpd = tempfile.mkdtemp(); scenes = spec["scenes"]
    # 1) narration + timings
    cov = spec.get("cover"); CD = 0.6 if cov else 0.0   # portada al principio (miniatura)
    plan, t0 = [], CD
    for i, sc in enumerate(scenes):
        words = scene_words(sc); ch = chunks_of(words)
        if sc.get("big"): ch = [[(sc["big"], True, M.C["white"])]] + ch
        say = sc.get("say") or " ".join(clean(l[0]) for l in sc["lines"])
        wav = os.path.join(tmpd, f"n{i}.wav"); ad = tts(say, wav)
        speech = ad if ad else max(2.2, sum(len(c) for c in ch) / 2.6)
        dur = speech + 0.8   # pausa para asimilar cada escena
        synced = bool(ad and LAST_WORDS)
        if synced:
            # subtitles follow the voice word by word (real timings from the TTS engine)
            hl = {norm(w) for l in sc["lines"] for grp in re.findall(r"\*([^*]+)\*", l[0]) for w in grp.split() if len(norm(w)) > 2}
            ch, times = timed_subtitles(say, LAST_WORDS, hl)
        else:
            weights = [max(1.0, sum(len(w[0]) for w in c) / 5) for c in ch]
            tot = sum(weights); times, acc = [], 0.08
            for wgt in weights: times.append(acc); acc += speech * wgt / tot
        plan.append(dict(scene=sc, chunks=ch, times=times, start=t0, dur=dur, wav=wav if ad else None,
                         icon=pick_icon(sc), big=bool(sc.get("big")) and not synced,
                         bigtop=sc.get("big") if synced else None))
        t0 += dur
    total = t0; narrated = any(p["wav"] for p in plan)
    accents = [M.C["cyan"], M.C["magenta"], M.C["orange"], M.C["violet"]]
    # 2) video per scene
    files = []
    if cov:
        import cover
        cimg = cover.render(cov, accents[0], seed, scenes[0].get("image"))
        cpng = os.path.join(tmpd, "cover.png"); cimg.save(cpng)
        cimg.save(os.path.splitext(outp)[0] + ".jpg", quality=90)
        cout = os.path.join(tmpd, "cover.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", cpng, "-vf",
                        f"format=yuv420p,loop=-1:1,trim=duration={CD}", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS), cout], check=True)
        files.append(cout)
    for i, p in enumerate(plan):
        accent = accents[i % 4]
        img = None
        if p["scene"].get("image"):
            try:
                import images
                img = images.search(p["scene"]["image"], seed + i)
            except Exception as e:
                print("image skipped:", e); img = None
        bg = images.background(img, (int(W * 1.12), int(H * 1.12)), accent) if img else M.make_bg(seed * 31 + i)
        BW, BH = bg.size
        n = int(round(p["dur"] * FPS)); out = os.path.join(tmpd, f"s{i}.mp4")
        pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                               "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
        for k in range(n):
            t = k / FPS; gt = p["start"] + t
            pulse = np.exp(-((gt % M.BEAT) / M.BEAT) * 6)
            ox = int((BW - W) / 2 + np.sin(gt * .35) * (BW - W) * .4); oy = int((BH - H) / 2 + np.cos(gt * .27) * (BH - H) * .4)
            fr = bg.crop((ox, oy, ox + W, oy + H)).convert("RGBA")
            # icon (faded, behind)
            if not img:
                il = Image.new("RGBA", (W, H), (0, 0, 0, 0)); idr = ImageDraw.Draw(il)
                draw_icon(idr, p["icon"], W / 2, H * .47, 330 * (1 + .05 * pulse), accent + (95,), gt)
                fr = Image.alpha_composite(fr, il.filter(ImageFilter.GaussianBlur(2)))
            # current chunk
            ci = max(j for j, tt in enumerate(p["times"]) if tt <= t) if t >= p["times"][0] else -1
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            if ci >= 0:
                kk = (t - p["times"][ci]) / 0.2
                if p["big"] and ci == 0:
                    d = ImageDraw.Draw(lay); txt = p["chunks"][0][0][0]
                    m = re.search(r"\d+(?:[.,]\d+)?", txt)
                    if m and kk < 4 and not re.fullmatch(r"(19|20)\d\d", m.group(0)):   # years don't count up
                        num = float(m.group(0).replace(",", ".")); cur = num * M.ease_out(kk / 4)
                        txt = txt[:m.start()] + (f"{cur:.0f}" if num == int(num) else f"{cur:.1f}".replace(".", ",")) + txt[m.end():]
                    s = .5 + .5 * M.back_out(kk, 3); f = M.font("Black", 300 * s)
                    d.text((W / 2, H * .47), txt, font=f, fill=accent, anchor="mm", stroke_width=10, stroke_fill=M.NIGHT)
                else:
                    draw_chunk(lay, p["chunks"][ci], kk, accent, cy=0.6 if p["bigtop"] else 0.47)
            if p["bigtop"]:
                d = ImageDraw.Draw(lay); txt = p["bigtop"]; kb = t / 0.2
                m = re.search(r"\d+(?:[.,]\d+)?", txt)
                if m and kb < 4 and not re.fullmatch(r"(19|20)\d\d", m.group(0)):
                    num = float(m.group(0).replace(",", ".")); cur = num * M.ease_out(kb / 4)
                    txt = txt[:m.start()] + (f"{cur:.0f}" if num == int(num) else f"{cur:.1f}".replace(".", ",")) + txt[m.end():]
                s = .5 + .5 * M.back_out(kb, 3); f = M.font("Black", 230 * s)
                d.text((W / 2, H * .33), txt, font=f, fill=accent, anchor="mm", stroke_width=9, stroke_fill=M.NIGHT)
            glow = lay.filter(ImageFilter.GaussianBlur(18))
            fr = Image.alpha_composite(Image.alpha_composite(fr, glow), lay)
            d = ImageDraw.Draw(fr)
            if p["scene"].get("pill"):
                kp = M.back_out(t / .3); f = M.font("Black", 40); tw = d.textlength(p["scene"]["pill"], font=f)
                y0 = 300 - int((1 - kp) * 80)
                d.rounded_rectangle((W / 2 - tw / 2 - 32, y0, W / 2 + tw / 2 + 32, y0 + 80), 40, fill=M.C[p["scene"].get("pill_color", "cyan")])
                d.text((W / 2, y0 + 40), p["scene"]["pill"], font=f, fill=M.NIGHT, anchor="mm")
            d.rounded_rectangle((W / 2 - 195, 140, W / 2 + 195, 212), 36, fill=M.C["cyan"])
            d.text((W / 2, 176), "TELECO · HOY", font=M.font("Black", 36), fill=M.NIGHT, anchor="mm")
            if img:
                d.text((W - 36, H - 44), "Imágenes: Pixabay", font=M.font("SemiBold", 24), fill=(200, 200, 215), anchor="rm")
            d.text((W / 2, H - 120), M.HANDLE, font=M.font("SemiBold", 34), fill=M.C["grey"], anchor="mm")
            d.rectangle((0, H - 16, W, H), fill=(30, 25, 60)); d.rectangle((0, H - 16, int(W * gt / total), H), fill=M.C["magenta"])
            fr = fr.convert("RGB")
            if t < .22:
                z = 1 + .08 * (1 - M.ease_out(t / .22)); zw, zh = int(W / z), int(H / z)
                sx, sy = int(rng.uniform(-1, 1) * 14 * (1 - t / .22)), int(rng.uniform(-1, 1) * 14 * (1 - t / .22))
                x0 = (W - zw) // 2 + sx; y0 = (H - zh) // 2 + sy
                fr = fr.crop((x0, y0, x0 + zw, y0 + zh)).resize((W, H), Image.BILINEAR)
                if i > 0: fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), .5 * (1 - t / .22))
            pr.stdin.write(fr.tobytes())
        pr.stdin.close()
        if pr.wait() != 0: raise SystemExit("ffmpeg failed")
        files.append(out)
    lst = os.path.join(tmpd, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    music = os.path.join(tmpd, "m.wav"); M.music(music, total, [p["start"] for p in plan], seed)
    if narrated:
        # place each narration clip at its scene start, then mix with quieter music
        parts = []
        for p in plan:
            parts += ["-i", p["wav"]] if p["wav"] else ["-f", "lavfi", "-t", "0.1", "-i", "anullsrc=r=22050:cl=mono"]
        flt = "".join(f"[{k + 1}:a]adelay={int(p['start'] * 1000)}|{int(p['start'] * 1000)},aresample=44100,aformat=channel_layouts=stereo[a{k}];"
                      for k, p in enumerate(plan))
        flt += "".join(f"[a{k}]" for k in range(len(plan))) + f"amix=inputs={len(plan)}:normalize=0,volume=1.6[voice];"
        flt += "[0:a]volume=0.45[mus];[voice][mus]amix=inputs=2:normalize=0,alimiter=limit=0.95[out]"
        mix = os.path.join(tmpd, "mix.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", music] + parts +
                       ["-filter_complex", flt, "-map", "[out]", "-t", f"{total:.3f}", mix], check=True)
        music = mix
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", music,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    outp + ".part.mp4"], check=True)
    os.rename(outp + ".part.mp4", outp)
    print(f"OK {outp} {total:.1f}s narrated={narrated} {os.path.getsize(outp) / 1e6:.1f}MB")
