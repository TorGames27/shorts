#!/usr/bin/env python3
"""Generate a punchy vertical YouTube Short (1080x1920, 30 fps): kinetic text + original beat-synced music.

Usage:  python3 tools/make_short.py spec.json out.mp4

spec.json:
{
  "seed": 7,                                   # 0-15: varies key, chords, melody, background
  "theme": "sunset",                           # optional: neon|sunset|ocean|matrix|fire|candy (default: by seed)
  "scenes": [
    {"lines": [["La IA ya no vive solo en el *data center*.", "xl", "white"],
               ["Ahora está entrando en la *antena*.", "xl", "cyan"]]},
    {"pill": "QUÉ ES AI-RAN", "pill_color": "violet",
     "lines": [["Redes de acceso radio con *IA integrada*.", "l", "white"],
               ["La antena decide en tiempo real.", "m", "grey"]]},
    {"pill": "ORANGE + ERICSSON", "big": "+20%",
     "lines": [["de velocidad de *bajada*", "l", "white"], ["Dato de las empresas", "s", "grey"]]},
    {"pill": "MI HIPÓTESIS", "pill_color": "magenta", "lines": [...]},
    {"lines": [["¿Ventaja real…", "xl", "white"], ["…o *humo*?", "xl", "magenta"],
               ["Te leo en comentarios ↓", "s", "grey"]]}
  ]
}
- "say" per scene (recommended): the sentence(s) the narrator reads. The subtitles show EXACTLY these words,
  synced word by word with the voice, so write them normally (digits, %, acronyms like 5G, IA, Windows XP,
  real names) - never phonetic spellings. "lines" are then only used to pick the *highlighted* words and as a
  fallback when there is no voice. If there is no
  narration engine (no PIPER_MODEL), the video is made without voice.
- "cover" (recommended): thumbnail shown as the first 0.3 s (Buffer thumbnailOffset 200 ms lands on it) and saved as <out>.jpg:
  {"kicker": "OPERADORAS", "title": "Tu factura *sube* en enero", "big": "+3,2%", "image": "smartphone bill"}
  title max ~6 words with 1-2 *highlights*; big = short key figure (optional); image = English Pixabay keywords.
- "icon" per scene (optional): antenna | chip | satellite | lock | cloud | globe (auto-picked from the text).
- "style": "captions" (default, big centred subtitles), "story" (explainer style: see tools/story.py) or "slides".
- Words between *asterisks* get a coloured highlighter (1-2 per scene, the key words).
- Sizes: xl | l | m | s.  Colors: white | grey | cyan | violet | magenta | orange.
- "big": a short figure ("+20%", "3x", "1.000 M€"); numbers count up.
- "dur" per scene optional (auto from word count, snapped to the beat). Keep total 25-45 s.
- No emojis (the font can't draw them); use ↓ → ✓ instead. Keep sentences short.
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + "/"   # Inter (SIL OFL)
_fc = {}
def font(w, s):
    k = (w, int(s))
    if k not in _fc: _fc[k] = ImageFont.truetype(FONT_DIR + f"Inter-{w}.otf", max(8, int(s)))
    return _fc[k]

C = {"white": (255, 255, 255), "grey": (200, 205, 235), "cyan": (0, 229, 255),
     "violet": (170, 100, 255), "magenta": (255, 40, 180), "orange": (255, 160, 30)}
NIGHT = (10, 6, 30)
# Colour themes: the names cyan/violet/magenta/orange in specs map to each theme's 4 accents,
# so every video (and every scene background) looks different. Chosen by "theme" or seed.
THEMES = [
    {"name": "neon",   "a": [(0, 229, 255), (170, 100, 255), (255, 40, 180), (255, 160, 30)],
     "bg": [(45, 5, 95), (10, 6, 30), (0, 40, 85)]},
    {"name": "sunset", "a": [(255, 170, 40), (255, 80, 120), (255, 60, 60), (255, 220, 90)],
     "bg": [(90, 20, 60), (25, 5, 30), (110, 40, 10)]},
    {"name": "ocean",  "a": [(0, 255, 200), (60, 140, 255), (0, 200, 255), (180, 255, 120)],
     "bg": [(0, 50, 80), (2, 12, 30), (0, 80, 90)]},
    {"name": "matrix", "a": [(60, 255, 120), (0, 220, 255), (200, 255, 60), (255, 255, 255)],
     "bg": [(0, 45, 20), (3, 12, 8), (0, 60, 50)]},
    {"name": "fire",   "a": [(255, 200, 0), (255, 90, 0), (255, 40, 80), (255, 240, 150)],
     "bg": [(80, 10, 0), (20, 4, 4), (90, 30, 0)]},
    {"name": "candy",  "a": [(255, 120, 220), (120, 200, 255), (190, 120, 255), (255, 230, 100)],
     "bg": [(70, 20, 90), (15, 8, 35), (20, 50, 100)]},
]
def apply_theme(th):
    C["cyan"], C["violet"], C["magenta"], C["orange"] = th["a"]
    global BG_STOPS; BG_STOPS = th["bg"]
BG_STOPS = THEMES[0]["bg"]
SIZES = {"xl": ("Black", 100), "l": ("ExtraBold", 80), "m": ("Bold", 58), "s": ("SemiBold", 44)}
import json as _json
try: BRAND = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand.json")))
except Exception: BRAND = {"name": "Nodo Cero", "handle": "@nodocero", "tagline": "Teleco & IT en un minuto"}
HANDLE = f"{BRAND['name']} · {BRAND['tagline']}"
BPM = 124
BEAT = 60 / BPM

def clamp(x): return max(0.0, min(1.0, x))
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def back_out(t, s=2.2):
    t = clamp(t); t -= 1; return t * t * ((s + 1) * t + s) + 1

# ---------------- background ----------------
def lin_grad(w, h, stops, angle):
    a = np.deg2rad(angle); y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    p = x * np.cos(a) + y * np.sin(a); p = (p - p.min()) / (p.max() - p.min())
    out = np.zeros((h, w, 3), np.float32); pos = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], np.float32)
    for c in range(3): out[..., c] = np.interp(p, pos, cols[:, c])
    return Image.fromarray(out.astype(np.uint8))

def make_bg(seed):
    """Oversized background (for slow camera drift)."""
    BW, BH = int(W * 1.15), int(H * 1.15)
    rng = np.random.default_rng(seed)
    im = lin_grad(BW, BH, [(0, BG_STOPS[0]), (0.5, BG_STOPS[1]), (1, BG_STOPS[2])], rng.uniform(20, 160)).convert("RGBA")
    bl = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); d = ImageDraw.Draw(bl)
    order = [(C["magenta"], 160), (C["cyan"], 140), (C["violet"], 160), (C["orange"], 120)]
    rng.shuffle(order)
    for col, a in order[:3]:
        cx, cy = rng.uniform(0, BW), rng.uniform(200, BH - 200); r = rng.uniform(420, 620)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col + (a,))
    im = Image.alpha_composite(im, bl.filter(ImageFilter.GaussianBlur(240)))
    gl = Image.new("RGBA", (BW, BH), (0, 0, 0, 0)); g = ImageDraw.Draw(gl)
    for x in range(0, BW, 90): g.line((x, 0, x, BH), fill=(255, 255, 255, 16), width=2)
    for y in range(0, BH, 90): g.line((0, y, BW, y), fill=(255, 255, 255, 16), width=2)
    return Image.alpha_composite(im, gl).convert("RGB")

# ---------------- text layout ----------------
TOK = re.compile(r"\*([^*]+)\*|(\S+)")
def tokens(text):
    """(word, highlighted, glued_to_previous)"""
    out, prev_end = [], -1
    for m in TOK.finditer(text):
        glued = m.start() == prev_end; prev_end = m.end()
        if m.group(1):
            for i, w in enumerate(m.group(1).split()): out.append((w, True, glued and i == 0))
        else: out.append((m.group(2), False, glued))
    return out

def layout(scene):
    meas = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for scale in [1.0, 0.92, 0.85, 0.78, 0.7, 0.64]:
        items, y, t0 = [], 470, 0.0
        if scene.get("pill"):
            items.append({"kind": "pill", "text": scene["pill"], "col": C[scene.get("pill_color", "cyan")], "y": y, "t": t0})
            y += 125; t0 += 0.18
        if scene.get("big"):
            px = int(250 * scale)
            items.append({"kind": "big", "text": scene["big"], "px": px, "y": y, "t": t0}); y += int(px * 1.15); t0 += 0.45
        for text, size, col in scene["lines"]:
            wgt, px = SIZES[size]; px = int(px * scale); f = font(wgt, px); sp = meas.textlength(" ", font=f)
            lh = int(px * 1.22); x = 80; line_y = y
            for w, hl, glued in tokens(text):
                ww = meas.textlength(w, font=f)
                if glued and x > 80: x -= sp
                elif x + ww > W - 80 and x > 80: x = 80; line_y += lh
                items.append({"kind": "word", "text": w, "hl": hl, "wgt": wgt, "px": px, "col": C[col],
                              "cx": x + ww / 2, "cy": line_y + px * 0.55, "w": ww, "t": t0})
                x += ww + sp; t0 += 0.085
            y = line_y + lh + int(34 * scale); t0 += 0.15
        if y < H - 240: return items, t0
    return items, t0

def scene_dur(scene, reveal_end):
    if scene.get("dur"): d = float(scene["dur"])
    else:
        words = sum(len(l[0].split()) for l in scene["lines"]) + len(scene.get("pill", "").split())
        d = max(reveal_end + 1.6, 1.2 + words / 3.2)
    half_bar = 2 * BEAT
    return max(4 * BEAT, round(d / half_bar) * half_bar)   # snap to the beat

# ---------------- drawing ----------------
def draw_items(lay, items, t, dur, hl_col):
    d = ImageDraw.Draw(lay)
    for it in items:
        lt = t - it["t"]
        if lt < 0: continue
        if it["kind"] == "pill":
            k = back_out(lt / 0.35); f = font("Black", 40); tw = d.textlength(it["text"], font=f)
            x0 = 80 - int((1 - k) * 420)
            d.rounded_rectangle((x0, it["y"], x0 + tw + 64, it["y"] + 80), 40, fill=it["col"])
            d.text((x0 + 32, it["y"] + 40), it["text"], font=f, fill=NIGHT, anchor="lm")
        elif it["kind"] == "big":
            k = back_out(lt / 0.45, 3.0); s = 0.4 + 0.6 * k
            txt = it["text"]; m = re.search(r"\d+(?:[.,]\d+)?", txt)
            if m and lt < 0.8:
                num = float(m.group(0).replace(".", "").replace(",", ".")) if "." in m.group(0) and len(m.group(0).split(".")[-1]) == 3 else float(m.group(0).replace(",", "."))
                cur = num * ease_out(lt / 0.8)
                s_num = f"{cur:,.0f}".replace(",", ".") if num >= 100 or num == int(num) else f"{cur:.1f}".replace(".", ",")
                txt = txt[:m.start()] + s_num + txt[m.end():]
            f = font("Black", it["px"] * s)
            d.text((80, it["y"] + it["px"] * 0.55), txt, font=f, fill=C["cyan"], anchor="lm")
        else:
            k = back_out(lt / 0.28, 2.6); a = clamp(lt / 0.1)
            if a <= 0: continue
            s = 0.55 + 0.45 * k; f = font(it["wgt"], it["px"] * s)
            col = it["col"]
            if it["hl"]:
                hk = ease_out((lt - 0.12) / 0.25)
                if hk > 0:
                    pad = 10; x0 = it["cx"] - it["w"] / 2 - pad; y0 = it["cy"] - it["px"] * 0.55
                    d.rounded_rectangle((x0, y0, x0 + (it["w"] + 2 * pad) * hk, y0 + it["px"] * 1.12), 12, fill=hl_col)
                col = NIGHT if hk > 0.5 else col
            d.text((it["cx"], it["cy"]), it["text"], font=f, fill=col + (int(255 * a),), anchor="mm")

def antenna(d, gt, pulse):
    cx, cy = 905, 300
    d.line((cx, cy, cx, cy + 120), fill=C["cyan"], width=8)
    d.polygon([(cx - 40, cy + 160), (cx + 40, cy + 160), (cx, cy + 40)], outline=C["cyan"], width=6)
    r0 = 12 + 10 * pulse
    d.ellipse((cx - r0, cy - r0, cx + r0, cy + r0), fill=C["magenta"])
    for i in range(4):
        r = ((gt * 160 + i * 60) % 240) + 30; a = max(0, 1 - r / 270)
        d.arc((cx - r, cy - r, cx + r, cy + r), 200, 340, fill=tuple(int(c * a) for c in C["cyan"]), width=6)

def render_scene(bg, scene, start, total, idx, out, rng):
    items, reveal_end = layout(scene); dur = scene_dur(scene, reveal_end)
    hl_col = [C["cyan"], C["magenta"], C["orange"], C["violet"]][idx % 4]
    n = int(round(dur * FPS)); tmp = out + ".part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    BW, BH = bg.size
    shake = [(rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(8)]
    for k in range(n):
        t = k / FPS; gt = start + t
        beat_ph = (gt % BEAT) / BEAT; pulse = np.exp(-beat_ph * 6)
        # camera drift + zoom punch at scene start
        ox = int((BW - W) / 2 + np.sin(gt * 0.35) * (BW - W) * 0.4)
        oy = int((BH - H) / 2 + np.cos(gt * 0.27) * (BH - H) * 0.4)
        frame = bg.crop((ox, oy, ox + W, oy + H)).convert("RGBA")
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_items(lay, items, t, dur, hl_col)
        # quick exit: slide up + fade in the last 0.18 s
        ex = ease_out((t - (dur - 0.18)) / 0.18)
        if ex > 0:
            lay = lay.transform((W, H), Image.AFFINE, (1, 0, 0, 0, 1, int(ex * 140)))
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * (1 - ex))))
        glow = lay.filter(ImageFilter.GaussianBlur(16))
        frame = Image.alpha_composite(Image.alpha_composite(frame, glow), lay)
        d = ImageDraw.Draw(frame)
        antenna(d, gt, pulse)
        d.rounded_rectangle((80, 140, 470, 212), 36, fill=C["cyan"])
        d.text((275, 176), "TELECO · HOY", font=font("Black", 36), fill=NIGHT, anchor="mm")
        d.text((80, H - 100), HANDLE, font=font("SemiBold", 34), fill=C["grey"])
        d.rectangle((0, H - 16, W, H), fill=(30, 25, 60))
        d.rectangle((0, H - 16, int(W * gt / total), H), fill=C["magenta"])
        frame = frame.convert("RGB")
        # zoom punch + shake + flash on the cut
        if t < 0.25:
            z = 1 + 0.09 * (1 - ease_out(t / 0.25))
            zw, zh = int(W / z), int(H / z); i_ = min(len(shake) - 1, k)
            sx = int(shake[i_][0] * 18 * (1 - t / 0.25)); sy = int(shake[i_][1] * 18 * (1 - t / 0.25))
            x0 = (W - zw) // 2 + sx; y0 = (H - zh) // 2 + sy
            frame = frame.crop((x0, y0, x0 + zw, y0 + zh)).resize((W, H), Image.BILINEAR)
        if t < 0.12 and idx > 0:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.55 * (1 - t / 0.12))
        # subtle beat flash
        frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.035 * pulse)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait() != 0: raise SystemExit("ffmpeg failed")
    os.rename(tmp, out)
    return dur

# ---------------- music (124 BPM, sidechained house/pop) ----------------
def music(path, total, cuts, seed):
    from scipy.signal import butter, lfilter
    from scipy.io import wavfile
    SR = 44100; rng = np.random.default_rng(seed + 100)
    N = int(SR * total) + SR; out = np.zeros((N, 2)); t_all = np.arange(N) / SR
    key = [0, 2, -3, 5, -2, 3, -5, 1][seed % 8]
    progs = [[(57, "m"), (53, "M"), (48, "M"), (55, "M")], [(57, "m"), (55, "M"), (53, "M"), (55, "M")],
             [(50, "m"), (58, "M"), (53, "M"), (48, "M")], [(52, "m"), (48, "M"), (55, "M"), (50, "M")]]
    prog = [(r + key, q) for r, q in progs[(seed // 2) % 4]]
    bar = 4 * BEAT
    note = lambda m: 440 * 2 ** ((m - 69) / 12)
    chord = lambda r, q: [r, r + (3 if q == "m" else 4), r + 7, r + 12]
    def bf(x, lo=None, hi=None, order=2):
        if lo and hi: b, a = butter(order, [lo / (SR / 2), hi / (SR / 2)], "band")
        elif lo: b, a = butter(order, lo / (SR / 2), "high")
        else: b, a = butter(order, hi / (SR / 2), "low")
        return lfilter(b, a, x)
    def saw(f, tt): return 2 * ((f * tt) % 1.0) - 1
    def add(st, sig, g=1.0, pan=0.5):
        st = int(st * SR); en = min(N, st + len(sig))
        if st >= N or en <= st: return
        out[st:en, 0] += sig[:en - st] * g * (1 - pan)
        out[st:en, 1] += sig[:en - st] * g * pan
    # sidechain envelope from kicks
    sc = np.ones(N)
    nbeats = int(total / BEAT) + 1
    for b in range(nbeats):
        st = int(b * BEAT * SR); ln = int(BEAT * SR); tt = np.arange(min(ln, N - st)) / SR
        sc[st:st + len(tt)] = 1 - 0.75 * np.exp(-tt * 9)
    # pads (supersaw chords)
    pads = np.zeros(N)
    for i in range(int(total / bar) + 1):
        r, q = prog[i % 4]; st = int(i * bar * SR); en = min(N, int((i + 1) * bar * SR)); tt = t_all[st:en] - i * bar
        seg = np.zeros(en - st)
        for m in chord(r, q):
            for det in (-0.15, -0.05, 0.05, 0.15): seg += saw(note(m) * 2 ** (det / 12), tt + rng.uniform(0, 1))
        pads[st:en] += seg * np.minimum(1, tt / 0.02)
    pads = bf(pads, hi=2600) * sc * 0.016
    out[:, 0] += pads; out[:, 1] += pads
    # offbeat bass
    for b in range(nbeats):
        s = b * BEAT + BEAT / 2; r, _ = prog[int(s // bar) % 4]; ln = int(BEAT / 2 * SR * 0.85)
        tt = np.arange(ln) / SR; sig = bf(saw(note(r - 12), tt), hi=700) * np.exp(-tt * 5)
        sig += np.sin(2 * np.pi * note(r - 24) * tt) * np.exp(-tt * 4) * 0.8
        add(s, sig, 0.32)
    # kick
    for b in range(nbeats):
        tt = np.arange(int(0.35 * SR)) / SR
        ph = 2 * np.pi * np.cumsum(45 + 110 * np.exp(-tt * 35)) / SR
        sig = np.sin(ph) * np.exp(-tt * 7) + bf(rng.standard_normal(len(tt)), lo=3000) * np.exp(-tt * 300) * 0.3
        add(b * BEAT, sig, 0.75)
    # clap on 2 & 4, hats
    for b in range(nbeats):
        if b % 2 == 1:
            ln = int(0.22 * SR); tt = np.arange(ln) / SR
            nz = bf(rng.standard_normal(ln), 1000, 5000); env = np.exp(-tt * 18)
            for o in (0, 0.012, 0.024): add(b * BEAT + o, nz * env, 0.16)
        ln = int(0.12 * SR); tt = np.arange(ln) / SR
        add(b * BEAT + BEAT / 2, bf(rng.standard_normal(ln), lo=8000) * np.exp(-tt * 25), 0.12, 0.6)
        for q in (0.25, 0.75):
            ln = int(0.03 * SR); tt = np.arange(ln) / SR
            add(b * BEAT + q * BEAT, bf(rng.standard_normal(ln), lo=9000) * np.exp(-tt * 120), 0.06, 0.4)
    # lead hook (pluck), from 2nd scene on
    motifs = [[0, 0, 7, 0, 10, 0, 7, 5], [12, 10, 7, 0, 7, 10, 12, 15], [0, 3, 7, 10, 7, 3, 0, -2], [7, 7, 10, 12, 10, 7, 5, 3]]
    mot = motifs[seed % 4]; lead_start = cuts[1] if len(cuts) > 1 else 0
    for k in range(int(total / (BEAT / 2))):
        s = k * BEAT / 2
        if s < lead_start or s > total - 1.0: continue
        r, q = prog[int(s // bar) % 4]; m = r + 12 + mot[k % 8] + (0 if q == "m" else 0)
        ln = int(0.22 * SR); tt = np.arange(ln) / SR
        sig = bf(saw(note(m), tt) + 0.5 * saw(note(m) * 1.005, tt), hi=3500) * np.exp(-tt * 12)
        add(s, sig, 0.07, 0.35 if k % 2 else 0.65)
    # risers before cuts + impacts on cuts
    for c in cuts[1:]:
        rl = 2 * BEAT; st = c - rl
        if st < 0: continue
        ln = int(rl * SR); tt = np.arange(ln) / SR; ramp = (tt / rl) ** 2
        nz = rng.standard_normal(ln); nz = bf(nz, lo=1500) * ramp * 0.22
        sw = np.sin(2 * np.pi * np.cumsum(300 + 1500 * ramp) / SR) * ramp * 0.05
        add(st, nz + sw, 1.0)
    for c in cuts:
        ln = int(1.2 * SR); tt = np.arange(ln) / SR
        boom = np.sin(2 * np.pi * np.cumsum(40 + 60 * np.exp(-tt * 10)) / SR) * np.exp(-tt * 3)
        crash = bf(rng.standard_normal(ln), lo=4000) * np.exp(-tt * 4) * 0.35
        add(c, boom * 0.5 + crash * 0.5, 0.8)
    out = out[:int(SR * total)]
    fo = int(1.2 * SR); out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    out = np.tanh(out * 1.8); out = out / np.max(np.abs(out)) * 0.45   # background level (~-19 dB mean)
    wavfile.write(path, SR, (out * 32767).astype(np.int16))

def main():
    spec = json.load(open(sys.argv[1])); outp = sys.argv[2]; seed = int(spec.get("seed", 0))
    th = next((t for t in THEMES if t["name"] == spec.get("theme")), THEMES[seed % len(THEMES)])
    if spec.get("style") == "story":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import make_short as MM, story
        MM.apply_theme(th); story.render(spec, outp); return
    if spec.get("style", "captions") == "captions":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import make_short as MM, captions
        MM.apply_theme(th); captions.render(spec, outp); return
    apply_theme(th)
    rng = np.random.default_rng(seed)
    scenes = spec["scenes"]
    durs = [scene_dur(s, layout(s)[1]) for s in scenes]; total = sum(durs)
    tmpd = tempfile.mkdtemp(); files = []; start = 0.0; cuts = []
    for i, sc in enumerate(scenes):
        bg = make_bg(seed * 31 + i)          # new colour layout every scene
        f = os.path.join(tmpd, f"s{i}.mp4"); cuts.append(start)
        start += render_scene(bg, sc, start, total, i, f, rng); files.append(f)
    lst = os.path.join(tmpd, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    wav = os.path.join(tmpd, "m.wav"); music(wav, total, cuts, seed)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    outp + ".part.mp4"], check=True)
    os.rename(outp + ".part.mp4", outp)
    print(f"OK {outp} {total:.1f}s {os.path.getsize(outp)/1e6:.1f}MB")

if __name__ == "__main__":
    main()
