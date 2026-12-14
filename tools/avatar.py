"""Avatar caricatura de Pablo (dibujado en código, sin fotos): busto con flequillo, ojos claros,
bigote fino, perilla bajo la barbilla y camiseta crema. 4 posiciones de boca (visemas) + parpadeo.

  sprites(width)      -> dict {(boca 0-3, ojos_cerrados bool): RGBA}  (se cachea)
  mouth_track(wavs, total, fps) -> array con la boca (0-3) de cada fotograma, a partir del volumen de la voz
  frame(spr, mouth, t, level) -> RGBA del avatar para ese instante (parpadeo y leve movimiento incluidos)
"""
import math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

DW, DH = 1000, 1100          # espacio de diseño
SS = 2                       # supersampling para bordes suaves

SKIN = (243, 205, 186); SKIN_D = (226, 178, 158); SKIN_DD = (205, 150, 132)
LINE = (70, 45, 40)
HAIR = (44, 30, 26); HAIR_L = (92, 62, 46); HAIR_H = (128, 92, 70)
BEARD = (48, 36, 30); MOUST = (150, 116, 86)
IRIS = (128, 170, 188); IRIS_D = (70, 105, 125)
LIP = (228, 160, 152); LIP_D = (196, 128, 122); MOUTH_IN = (72, 22, 32); TEETH = (250, 248, 244); TONGUE = (205, 90, 100)
SHIRT = (238, 232, 214); SHIRT_D = (214, 206, 186)

def _s(v): return int(round(v * SS))
def _box(x0, y0, x1, y1): return (_s(x0), _s(y0), _s(x1), _s(y1))
def _pts(p): return [(_s(x), _s(y)) for x, y in p]

def _ellipse_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
            for a in np.linspace(a0, a1, n)]

def _face_poly():
    """Cara redondeada: frente ancha, mandíbula suave, barbilla algo marcada."""
    pts = []
    for a in np.linspace(180, 360, 30):           # mitad superior
        pts.append((500 + 262 * math.cos(math.radians(a)), 520 + 300 * math.sin(math.radians(a))))
    for a in np.linspace(0, 180, 40):             # mitad inferior (mandíbula)
        r = math.radians(a)
        x = 500 + 262 * math.cos(r) * (1 - .18 * math.sin(r) ** 2)
        y = 520 + 318 * math.sin(r)
        pts.append((x, y))
    return pts

def _base(seed=7):
    """Todo menos ojos y boca (no cambia entre fotogramas)."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (_s(DW), _s(DH)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # camiseta y hombros
    d.rounded_rectangle(_box(60, 905, 940, 1400), _s(260), fill=SHIRT, outline=LINE, width=_s(6))
    d.arc(_box(150, 1000, 330, 1400), 200, 280, fill=SHIRT_D, width=_s(10))
    d.arc(_box(670, 1000, 850, 1400), 260, 340, fill=SHIRT_D, width=_s(10))
    # cuello: forma de U que entra en el cuello redondo de la camiseta, sin contorno duro
    neck = [(412, 740), (408, 880)] + [(500 + 92 * math.cos(math.radians(a)), 900 + 48 * math.sin(math.radians(a))) for a in np.linspace(180, 0, 30)] + [(592, 880), (588, 740)]
    d.polygon(_pts(neck), fill=SKIN_D)
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).ellipse(_box(400, 760, 600, 860), fill=120)
    im.paste(Image.new("RGBA", im.size, SKIN_DD + (255,)), (0, 0), sh.filter(ImageFilter.GaussianBlur(_s(22))))
    d.arc(_box(394, 838, 606, 968), 8, 172, fill=SHIRT_D, width=_s(20))
    d.arc(_box(384, 828, 616, 978), 8, 172, fill=LINE, width=_s(4))
    # pelo de detrás
    d.ellipse(_box(195, 110, 805, 700), fill=HAIR)
    # orejas
    for x0 in (212, 718):
        d.ellipse(_box(x0, 470, x0 + 72, 630), fill=SKIN, outline=LINE, width=_s(5))
        d.arc(_box(x0 + 18, 500, x0 + 54, 600), 100 if x0 < 500 else -80, 260 if x0 < 500 else 80, fill=SKIN_DD, width=_s(6))
    # cara
    face = _face_poly()
    d.polygon(_pts(face), fill=SKIN)
    # sombra lateral suave
    sh = Image.new("L", im.size, 0); ds = ImageDraw.Draw(sh)
    ds.ellipse(_box(170, 260, 360, 860), fill=70); ds.ellipse(_box(640, 260, 830, 860), fill=70)
    fm = Image.new("L", im.size, 0); ImageDraw.Draw(fm).polygon(_pts(face), fill=255)
    sh = ImageChops.multiply(sh.filter(ImageFilter.GaussianBlur(_s(40))), fm)
    im.paste(Image.new("RGBA", im.size, SKIN_DD + (255,)), (0, 0), sh)
    # mofletes
    bl = Image.new("L", im.size, 0); db = ImageDraw.Draw(bl)
    db.ellipse(_box(300, 600, 400, 670), fill=45); db.ellipse(_box(600, 600, 700, 670), fill=45)
    im.paste(Image.new("RGBA", im.size, (240, 140, 140, 255)), (0, 0), bl.filter(ImageFilter.GaussianBlur(_s(18))))
    # contorno de la cara (encima de la barba)
    d.line(_pts(face + face[:1]), fill=LINE, width=_s(6), joint="curve")
    # nariz
    d.ellipse(_box(452, 600, 548, 672), fill=SKIN_D)
    d.ellipse(_box(462, 598, 538, 655), fill=SKIN)
    d.ellipse(_box(488, 606, 512, 624), fill=(252, 228, 214))
    d.ellipse(_box(462, 646, 486, 662), fill=SKIN_DD); d.ellipse(_box(514, 646, 538, 662), fill=SKIN_DD)
    d.arc(_box(445, 560, 500, 668), 100, 200, fill=SKIN_DD, width=_s(4))
    # bigote fino y claro
    for _ in range(170):
        x = rng.uniform(410, 590); cx = (x - 500) / 90
        y = 697 + 10 * cx * cx + rng.uniform(-6, 5)
        ang = (-.6 if x < 500 else .6) + rng.uniform(-.3, .3)
        d.line(_pts([(x, y), (x + 12 * math.sin(ang), y + 12 * math.cos(abs(ang)))]), fill=MOUST + (210,), width=_s(2))
    # cejas (casi tapadas por el flequillo)
    d.line(_pts([(345, 455), (395, 445), (448, 452)]), fill=HAIR, width=_s(14), joint="curve")
    d.line(_pts([(552, 452), (605, 445), (655, 455)]), fill=HAIR, width=_s(14), joint="curve")
    # pelo de delante: casquete + flequillo de puntas hasta las cejas
    top = _ellipse_pts(500, 410, 300, 300, 180, 360, 40)
    fr = [(770, 400)]
    xs = np.linspace(770, 230, 19)
    for k, x in enumerate(xs[1:-1], 1):
        tip = 455 + (40 if k % 3 == 0 else 18) + rng.uniform(-10, 12) + (25 if 6 < k < 13 else 0)
        mid = tip - rng.uniform(55, 85)
        fr += [(x + 14, mid), (x + rng.uniform(-6, 6), tip)]
    fr += [(230, 400)]
    d.polygon(_pts(top + fr), fill=HAIR)
    d.polygon(_pts([(212, 380), (250, 360), (262, 560), (228, 520)]), fill=HAIR)   # patillas
    d.polygon(_pts([(788, 380), (750, 360), (738, 560), (772, 520)]), fill=HAIR)
    # mechones y brillos
    for _ in range(22):
        x0 = rng.uniform(250, 750); y0 = rng.uniform(150, 260)
        x1 = x0 + rng.uniform(-40, 40); y1 = rng.uniform(330, 430)
        col = HAIR_L if rng.random() < .7 else HAIR_H
        d.line(_pts([(x0, y0), ((x0 + x1) / 2 + rng.uniform(-25, 25), (y0 + y1) / 2), (x1, y1)]), fill=col, width=_s(rng.uniform(3, 6)), joint="curve")
    for _ in range(16):   # pelos de punta arriba
        a = math.radians(rng.uniform(200, 340)); x = 500 + 300 * math.cos(a); y = 410 + 300 * math.sin(a)
        d.line(_pts([(x, y), (x + 40 * math.cos(a) + rng.uniform(-15, 15), y + 40 * math.sin(a))]), fill=HAIR, width=_s(4))
    d.line(_pts(top), fill=LINE, width=_s(5), joint="curve")
    return im

def _eyes(d, closed):
    for cx in (398, 602):
        cy = 525
        if closed:
            d.arc(_box(cx - 58, cy - 20, cx + 58, cy + 26), 10, 170, fill=LINE, width=_s(7))
            continue
        d.ellipse(_box(cx - 62, cy - 36, cx + 62, cy + 36), fill=(255, 255, 255), outline=LINE, width=_s(5))
        d.ellipse(_box(cx - 33, cy - 31, cx + 33, cy + 35), fill=IRIS, outline=IRIS_D, width=_s(5))
        d.ellipse(_box(cx - 13, cy - 11, cx + 13, cy + 15), fill=(20, 20, 26))
        d.ellipse(_box(cx + 6, cy - 20, cx + 20, cy - 6), fill=(255, 255, 255))
        # párpado superior relajado (mirada tranquila de la foto)
        d.chord(_box(cx - 66, cy - 58, cx + 66, cy + 10), 180, 360, fill=SKIN)
        d.line(_pts([(cx - 62, cy - 12), (cx, cy - 26), (cx + 62, cy - 12)]), fill=LINE, width=_s(7), joint="curve")
        d.arc(_box(cx - 56, cy + 10, cx + 56, cy + 44), 20, 160, fill=(230, 160, 150), width=_s(3))

def _mouth(d, m):
    cx, cy = 500, 748
    w = [80, 66, 76, 84][m]; h = [0, 18, 34, 52][m]
    if m == 0:
        d.line(_pts([(cx - w / 2 + 8, cy - 2), (cx - 14, cy + 2), (cx, cy), (cx + 14, cy + 2), (cx + w / 2 - 8, cy - 2)]), fill=LIP_D, width=_s(5), joint="curve")
        d.chord(_box(cx - 26, cy + 2, cx + 26, cy + 16), 0, 180, fill=LIP)
        return
    d.ellipse(_box(cx - w / 2 - 4, cy - 12 - h / 2, cx + w / 2 + 4, cy + 10 + h / 2), fill=LIP)
    d.ellipse(_box(cx - w / 2, cy - 8 - h / 2, cx + w / 2, cy + 6 + h / 2), fill=MOUTH_IN)
    if m >= 2:
        d.chord(_box(cx - w / 2 + 8, cy - 8 - h / 2, cx + w / 2 - 8, cy - 8 - h / 2 + 30), 0, 180, fill=TEETH)
    if m == 3:
        d.chord(_box(cx - 30, cy + h / 2 - 26, cx + 30, cy + h / 2 + 12), 180, 360, fill=TONGUE)

_CACHE = {}
def sprites(width=700):
    if width in _CACHE: return _CACHE[width]
    base = _base(); out = {}
    hgt = int(width * DH / DW)
    for m in range(4):
        for closed in (False, True):
            im = base.copy(); d = ImageDraw.Draw(im)
            _eyes(d, closed); _mouth(d, m)
            out[(m, closed)] = im.resize((width, hgt), Image.LANCZOS)
    _CACHE[width] = out
    return out

def _env(path):
    with wave.open(path) as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    a = np.frombuffer(raw, np.int16 if sw == 2 else np.int32).astype(np.float32)
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    return a / (32768.0 if sw == 2 else 2147483648.0), sr

def mouth_track(segments, total, fps):
    """segments: [(wav_path, start_s)]. Devuelve (boca 0-3, nivel 0-1) por fotograma."""
    n = int(math.ceil(total * fps)) + 2; lev = np.zeros(n, np.float32)
    for path, st in segments:
        try: a, sr = _env(path)
        except Exception: continue
        hop = sr / fps
        for k in range(int(len(a) / hop)):
            f = int(round(st * fps)) + k
            if 0 <= f < n:
                seg = a[int(k * hop):int((k + 1) * hop)]
                lev[f] = max(lev[f], float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0)
    if lev.max() > 0: lev = lev / np.percentile(lev[lev > 0], 95)
    lev = np.clip(lev, 0, 1)
    sm = np.convolve(lev, [.25, .5, .25], "same")
    mouth = np.digitize(sm, [.12, .35, .62]).astype(int)
    # que no se quede quieta con la boca igual muchos fotogramas seguidos mientras habla
    for i in range(2, n):
        if mouth[i] > 0 and mouth[i] == mouth[i - 1] == mouth[i - 2]: mouth[i] = max(1, mouth[i] - 1)
    return mouth, sm

def frame(spr, mouth, t, level=0.0):
    """Parpadeo cada ~3,5 s y un leve balanceo al hablar."""
    blink = (t % 3.7) < .12 or (t % 11.3) < .1
    im = spr[(int(mouth), blink)]
    return im, int(-6 * level + 3 * math.sin(t * 1.3)), int(2 * math.sin(t * .9))
