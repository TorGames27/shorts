#!/usr/bin/env python3
"""Generate a vertical YouTube Short (1080x1920, 30 fps) with animated text and original music.

Usage:  python3 tools/make_short.py spec.json out.mp4

spec.json:
{
  "seed": 7,                       # varies music + background (optional)
  "scenes": [
    {"lines": [["La IA ya no vive solo en el data center.", "xl", "white"],
               ["Ahora está entrando en la antena.", "xl", "cyan"]]},
    {"pill": "QUÉ ES AI-RAN", "pill_color": "violet",
     "lines": [["Redes de acceso radio con IA integrada.", "l", "white"],
               ["La estación base decide en tiempo real.", "m", "grey"]]},
    {"pill": "ORANGE + ERICSSON", "big": "+20%",
     "lines": [["de velocidad de bajada", "l", "white"], ["Dato de las empresas", "s", "grey"]]},
    {"pill": "MI HIPÓTESIS", "pill_color": "magenta", "lines": [...]},
    {"lines": [["¿Ventaja real…", "xl", "white"], ["…o humo?", "xl", "magenta"],
               ["Te leo en comentarios ↓", "s", "grey"]]}
  ]
}
Sizes: xl | l | m | s.  Colors: white | grey | cyan | violet | magenta | orange.
"dur" per scene is optional (auto from word count). Keep total 25-45 s.
No emojis (the font can't draw them); use ↓ → ✓ instead.
"""
import json, math, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
FONT_DIR = "/usr/share/fonts/opentype/inter/"
def font(w, s): return ImageFont.truetype(FONT_DIR + f"Inter-{w}.otf", s)

C = {"white": (255, 255, 255), "grey": (190, 195, 225), "cyan": (0, 229, 255),
     "violet": (160, 90, 255), "magenta": (255, 40, 180), "orange": (255, 150, 30)}
NIGHT = (10, 6, 30)
SIZES = {"xl": ("Black", 96), "l": ("ExtraBold", 78), "m": ("SemiBold", 58), "s": ("SemiBold", 44)}
HANDLE = "Pablo Trevejo · Teleco & IT"

def ease(t): t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def lin_grad(w, h, stops, angle):
    a = np.deg2rad(angle); y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    p = x * np.cos(a) + y * np.sin(a); p = (p - p.min()) / (p.max() - p.min())
    out = np.zeros((h, w, 3), np.float32); pos = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], np.float32)
    for c in range(3): out[..., c] = np.interp(p, pos, cols[:, c])
    return Image.fromarray(out.astype(np.uint8))

def make_bg(seed):
    rng = np.random.default_rng(seed)
    im = lin_grad(W, H, [(0, (35, 5, 80)), (0.5, NIGHT), (1, (0, 35, 75))], 70).convert("RGBA")
    bl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(bl)
    for col, a in [(C["magenta"], 140), (C["cyan"], 120), (C["violet"], 140)]:
        cx, cy = rng.uniform(0, W), rng.uniform(200, H - 200); r = rng.uniform(380, 560)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col + (a,))
    im = Image.alpha_composite(im, bl.filter(ImageFilter.GaussianBlur(230)))
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(gl)
    for x in range(0, W, 90): g.line((x, 0, x, H), fill=(255, 255, 255, 14), width=2)
    for y in range(0, H, 90): g.line((0, y, W, y), fill=(255, 255, 255, 14), width=2)
    im = Image.alpha_composite(im, gl)
    # header pill + handle (static)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((80, 140, 470, 212), 36, fill=C["cyan"])
    d.text((275, 176), "TELECO · HOY", font=font("Black", 36), fill=NIGHT, anchor="mm")
    d.text((80, H - 100), HANDLE, font=font("SemiBold", 34), fill=C["grey"])
    return im

def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def antenna(d, t):
    cx, cy = 905, 300
    d.line((cx, cy, cx, cy + 120), fill=C["cyan"], width=8)
    d.polygon([(cx - 40, cy + 160), (cx + 40, cy + 160), (cx, cy + 40)], outline=C["cyan"], width=6)
    d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=C["magenta"])
    for i in range(4):
        r = ((t * 120 + i * 60) % 240) + 30; a = max(0, 1 - r / 270)
        col = tuple(int(c * a) for c in C["cyan"]) + (int(255 * a),)
        d.arc((cx - r, cy - r, cx + r, cy + r), 200, 340, fill=col, width=6)

def layout(scene, measure):
    """Return list of drawable items with y positions; shrink fonts if they don't fit."""
    for scale in [1.0, 0.92, 0.85, 0.78, 0.7]:
        items, y = [], 470
        if scene.get("pill"):
            items.append(("pill", scene["pill"], C[scene.get("pill_color", "cyan")], y)); y += 120
        if scene.get("big"):
            f = font("Black", int(260 * scale)); items.append(("big", scene["big"], f, y)); y += int(300 * scale)
        for text, size, col in scene["lines"]:
            wgt, px = SIZES[size]; f = font(wgt, int(px * scale))
            ls = wrap(measure, text, f, W - 170); lh = int(f.size * 1.2)
            items.append(("text", ls, f, C[col], y, lh)); y += lh * len(ls) + int(40 * scale)
        if y < H - 230: return items
    return items

def auto_dur(scene):
    words = sum(len(l[0].split()) for l in scene["lines"]) + len(scene.get("pill", "").split())
    return max(3.5, min(8.0, 1.6 + words / 3.0))

def render_scene(bg, scene, start, total, out):
    dur = scene.get("dur") or auto_dur(scene)
    meas = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    items = layout(scene, meas)
    n = int(round(dur * FPS)); tmp = out + ".part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k in range(n):
        t = k / FPS; gt = start + t
        im = bg.copy(); d = ImageDraw.Draw(im); antenna(d, gt)
        out_a = ease((t - (dur - 0.3)) / 0.3)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        delay = 0.0
        for it in items:
            k_ = ease((t - delay) / 0.45); a = k_ * (1 - out_a); dy = int((1 - k_) * 60)
            if a > 0:
                A = int(255 * a)
                if it[0] == "pill":
                    f = font("Black", 40); tw = ld.textlength(it[1], font=f)
                    ld.rounded_rectangle((80, it[3] + dy, 80 + tw + 64, it[3] + dy + 78), 39, fill=it[2] + (A,))
                    ld.text((112, it[3] + dy + 39), it[1], font=f, fill=NIGHT + (A,), anchor="lm")
                elif it[0] == "big":
                    s = 0.75 + 0.25 * k_; f = font("Black", int(it[2].size * s))
                    ld.text((80, it[3]), it[1], font=f, fill=C["cyan"] + (A,))
                else:
                    _, ls, f, col, y, lh = it; yy = y + dy
                    for ln in ls: ld.text((80, yy), ln, font=f, fill=col + (A,)); yy += lh
            delay += 0.5 if it[0] != "text" else 0.7
        glow = lay.filter(ImageFilter.GaussianBlur(14))
        im = Image.alpha_composite(Image.alpha_composite(im, glow), lay)
        d = ImageDraw.Draw(im)
        d.rectangle((0, H - 14, W, H), fill=(30, 25, 60))
        d.rectangle((0, H - 14, int(W * gt / total), H), fill=C["magenta"])
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0: raise SystemExit("ffmpeg failed")
    os.rename(tmp, out)
    return dur

# ---------------- music ----------------
def music(path, dur, seed):
    from scipy.signal import butter, lfilter
    SR = 44100; rng = np.random.default_rng(seed)
    progs = [[[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]],
             [[50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 60]],
             [[52, 59, 64, 67], [48, 55, 60, 64], [55, 62, 67, 71], [50, 57, 62, 66]],
             [[53, 60, 65, 69], [55, 62, 67, 70], [57, 64, 69, 72], [52, 59, 64, 67]]]
    prog = progs[seed % len(progs)]; bpm = [96, 100, 104, 110][seed // 4 % 4]; beat = 60 / bpm; bar = 4 * beat
    N = int(SR * dur); out = np.zeros((N, 2))
    note = lambda m: 440 * 2 ** ((m - 69) / 12)
    def lp(x, fc): b, a = butter(2, fc / (SR / 2), "low"); return lfilter(b, a, x)
    for i in range(int(dur / (2 * bar)) + 1):
        st = int(i * 2 * bar * SR)
        if st >= N: break
        en = min(N, st + int(2 * bar * SR)); tt = np.arange(en - st) / SR
        env = np.minimum(1, tt / 0.6) * np.minimum(1, np.maximum(0, (2 * bar - tt) / 0.4))
        for m in prog[i % 4]:
            for det, pan in [(-0.12, 0.3), (0.12, 0.7)]:
                ff = note(m) * 2 ** (det / 12)
                w = lp(sum(np.sin(2 * np.pi * ff * k * tt) / k for k in range(1, 6)), 1800) * env * 0.035
                out[st:en, 0] += w * (1 - pan); out[st:en, 1] += w * pan
    for k in range(int(dur / (beat / 2))):
        s = k * beat / 2; st = int(s * SR); ln = int(beat / 2 * SR * 0.9)
        if st + ln > N: break
        tt = np.arange(ln) / SR; f = note(prog[int(s // (2 * bar)) % 4][0] - 12)
        out[st:st + ln] += ((np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 6) * 0.18)[:, None]
    pat = [0, 2, 3, 1, 2, 3, 1, 2] if seed % 2 == 0 else [0, 1, 2, 3, 2, 1, 3, 2]
    for k in range(int(dur / (beat / 4))):
        s = k * beat / 4
        if s < 2 * bar: continue
        st = int(s * SR); ln = int(0.35 * SR)
        if st + ln > N: break
        tt = np.arange(ln) / SR; m = prog[int(s // (2 * bar)) % 4][pat[k % 8]] + 12
        w = np.sin(2 * np.pi * note(m) * tt) * np.exp(-tt * 9) * 0.05; pan = 0.3 if k % 2 else 0.7
        out[st:st + ln, 0] += w * (1 - pan); out[st:st + ln, 1] += w * pan
    for k in range(int(dur / beat)):
        s = k * beat
        if s < bar: continue
        st = int(s * SR); ln = int(0.3 * SR)
        if st + ln < N:
            tt = np.arange(ln) / SR; ph = 2 * np.pi * np.cumsum(50 + 90 * np.exp(-tt * 30)) / SR
            out[st:st + ln] += (np.sin(ph) * np.exp(-tt * 9) * 0.45)[:, None]
        hs = int((s + beat / 2) * SR); ln = int(0.06 * SR)
        if hs + ln < N:
            b, a = butter(2, 7000 / (SR / 2), "high"); nz = lfilter(b, a, rng.standard_normal(ln))
            out[hs:hs + ln] += (nz * np.exp(-np.arange(ln) / SR * 60) * 0.05)[:, None]
        if k % 2 == 1:
            ln = int(0.18 * SR)
            if st + ln < N:
                b, a = butter(2, [1200 / (SR / 2), 4000 / (SR / 2)], "band"); nz = lfilter(b, a, rng.standard_normal(ln))
                out[st:st + ln] += (nz * np.exp(-np.arange(ln) / SR * 22) * 0.12)[:, None]
    fade = np.ones(N); fi, fo = int(0.5 * SR), int(2 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    out = np.tanh(out * fade[:, None] * 1.2); out = out / np.max(np.abs(out)) * 0.6
    from scipy.io import wavfile
    wavfile.write(path, SR, (out * 32767).astype(np.int16))

def main():
    spec = json.load(open(sys.argv[1])); outp = sys.argv[2]; seed = int(spec.get("seed", 0))
    scenes = spec["scenes"]; total = sum(s.get("dur") or auto_dur(s) for s in scenes)
    bg = make_bg(seed); tmpd = tempfile.mkdtemp(); files = []; start = 0.0
    for i, sc in enumerate(scenes):
        f = os.path.join(tmpd, f"s{i}.mp4"); start += render_scene(bg, sc, start, total, f); files.append(f)
    lst = os.path.join(tmpd, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    wav = os.path.join(tmpd, "m.wav"); music(wav, total, seed)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    outp + ".part.mp4"], check=True)
    os.rename(outp + ".part.mp4", outp)
    print(f"OK {outp} {total:.1f}s {os.path.getsize(outp)/1e6:.1f}MB")

if __name__ == "__main__":
    main()
