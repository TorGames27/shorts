"""Avatar caricatura de Pablo (dibujado en código, sin fotos): busto con flequillo, ojos claros,
bigote fino, perilla bajo la barbilla y camiseta crema. 4 posiciones de boca (visemas) + parpadeo.

  sprites(width)      -> dict {(boca 0-3, ojos_cerrados bool): RGBA}  (se cachea)
  mouth_track(wavs, total, fps) -> array con la boca (0-3) de cada fotograma, a partir del volumen de la voz
  frame(spr, mouth, t, level) -> RGBA del avatar para ese instante (parpadeo y leve movimiento incluidos)
"""
import math, os, wave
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

# 6 conjuntos de ropa que rotan entre vídeos (set_outfit antes de crear sprites/cuerpo)
OUTFITS = [
    {"name": "camiseta crema", "top": (238, 232, 214), "top_d": (214, 206, 186), "legs": (58, 78, 118), "legs_d": (42, 58, 92), "long": False, "detail": None},
    {"name": "sudadera negra", "top": (40, 42, 48), "top_d": (25, 26, 31), "legs": (70, 74, 84), "legs_d": (52, 55, 64), "long": True, "detail": "hoodie"},
    {"name": "camisa azul", "top": (150, 190, 228), "top_d": (118, 158, 200), "legs": (196, 176, 136), "legs_d": (168, 148, 110), "long": True, "detail": "shirt"},
    {"name": "polo verde", "top": (46, 120, 90), "top_d": (32, 92, 68), "legs": (58, 78, 118), "legs_d": (42, 58, 92), "long": False, "detail": "polo"},
    {"name": "camiseta negra código", "top": (28, 28, 32), "top_d": (16, 16, 20), "legs": (120, 124, 132), "legs_d": (96, 100, 108), "long": False, "detail": "logo"},
    {"name": "jersey granate", "top": (122, 34, 48), "top_d": (96, 24, 36), "legs": (36, 46, 70), "legs_d": (26, 34, 54), "long": True, "detail": "sweater"},
]
OUTFIT = OUTFITS[0]
def set_outfit(i):
    global OUTFIT, SHIRT, SHIRT_D, JEANS, JEANS_D
    OUTFIT = OUTFITS[int(i) % len(OUTFITS)]
    SHIRT, SHIRT_D, JEANS, JEANS_D = OUTFIT["top"], OUTFIT["top_d"], OUTFIT["legs"], OUTFIT["legs_d"]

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

def _base(seed=7, shoulders=True):
    """Todo menos ojos y boca (no cambia entre fotogramas)."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (_s(DW), _s(DH)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # camiseta y hombros
    if shoulders:
        d.rounded_rectangle(_box(60, 905, 940, 1400), _s(260), fill=SHIRT, outline=LINE, width=_s(6))
        d.arc(_box(150, 1000, 330, 1400), 200, 280, fill=SHIRT_D, width=_s(10))
        d.arc(_box(670, 1000, 850, 1400), 260, 340, fill=SHIRT_D, width=_s(10))
    else:
        d.rounded_rectangle(_box(170, 925, 830, 1300), _s(150), fill=SHIRT, outline=LINE, width=_s(6))
    # cuello: forma de U que entra en el cuello redondo de la camiseta, sin contorno duro
    neck = [(412, 740), (408, 880)] + [(500 + 92 * math.cos(math.radians(a)), 900 + 48 * math.sin(math.radians(a))) for a in np.linspace(180, 0, 30)] + [(592, 880), (588, 740)]
    d.polygon(_pts(neck), fill=SKIN_D)
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).ellipse(_box(400, 760, 600, 860), fill=120)
    im.paste(Image.new("RGBA", im.size, SKIN_DD + (255,)), (0, 0), sh.filter(ImageFilter.GaussianBlur(_s(22))))
    det = OUTFIT["detail"]
    if det == "hoodie":   # capucha alrededor del cuello + cordones
        d.arc(_box(330, 800, 670, 1000), 0, 180, fill=SHIRT_D, width=_s(46))
        d.arc(_box(318, 788, 682, 1012), 0, 180, fill=LINE, width=_s(4))
        for x in (455, 545): d.line(_pts([(x, 975), (x + (x - 500) * .1, 1090)]), fill=(225, 225, 225), width=_s(7))
    elif det in ("shirt", "polo"):   # cuello con picos
        d.arc(_box(394, 838, 606, 968), 8, 172, fill=SHIRT_D, width=_s(14))
        for sd in (-1, 1):
            d.polygon(_pts([(500 + sd * 6, 965), (500 + sd * 105, 905), (500 + sd * 120, 935), (500 + sd * 40, 1010)]), fill=SHIRT, outline=LINE, width=_s(4))
        n_btn = 4 if det == "shirt" else 2
        for j in range(n_btn): d.ellipse(_box(492, 1000 + j * 70, 508, 1016 + j * 70), fill=(245, 245, 245), outline=LINE, width=_s(2))
    else:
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
def sprites(width=700, shoulders=True):
    key = (width, shoulders, OUTFIT["name"])
    if key in _CACHE: return _CACHE[key]
    base = _base(shoulders=shoulders); out = {}
    hgt = int(width * DH / DW)
    for m in range(4):
        for closed in (False, True):
            im = base.copy(); d = ImageDraw.Draw(im)
            _eyes(d, closed); _mouth(d, m)
            out[(m, closed)] = im.resize((width, hgt), Image.LANCZOS)
    _CACHE[key] = out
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


# =====================================================================================
# CUERPO + GESTOS
# Figura completa (camiseta, vaqueros, zapatillas) con brazos que gesticulan según el guion:
# saludo al empezar, señalar el dato, contar con los dedos los pasos, mano en la barbilla en
# "MI HIPÓTESIS", encoger los hombros en la pregunta final, y manos que se mueven al hablar.
# Coordenadas de diseño = las de la cabeza (1000x1100) desplazadas OX en un lienzo de BW x BH.
# =====================================================================================
OX, BW, BH = 200, 1400, 2880   # figura de ~1,70: unas 3,8 cabezas de alto
JEANS = (58, 78, 118); JEANS_D = (42, 58, 92); SHOE = (245, 245, 245)
SH_L, SH_R = (222, 1035), (778, 1035)        # hombros (diseño)
L1, L2 = 300, 290                            # brazo, antebrazo

def _body_static(scale, stride=0):
    k = scale * SS
    im = Image.new("RGBA", (int(BW * k), int(BH * k)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    P = lambda pts: [((x + OX) * k, y * k) for x, y in pts]
    B = lambda x0, y0, x1, y1: ((x0 + OX) * k, y0 * k, (x1 + OX) * k, y1 * k)
    # piernas (vaqueros) y zapatillas; stride = -1/0/1 para el paso al andar
    for side in (-1, 1):
        cx = 500 + side * 118; sw = side * 28 * abs(stride)
        d.polygon(P([(cx - 120, 1800), (cx + 120, 1800), (cx + 90 + sw, 2700), (cx - 90 + sw, 2700)]), fill=JEANS, outline=LINE, width=int(5 * k))
        d.line(P([(cx + side * 58, 1860), (cx + side * 44 + sw, 2680)]), fill=JEANS_D, width=int(6 * k))
        fy = 2690 - (40 if stride and side == stride else 0)
        d.rounded_rectangle(B(cx - 112 + side * 25 + sw, fy - 20, cx + 112 + side * 25 + sw, fy + 75), int(45 * k), fill=SHOE, outline=LINE, width=int(5 * k))
        d.line(P([(cx - 98 + side * 25 + sw, fy + 50), (cx + 98 + side * 25 + sw, fy + 50)]), fill=(200, 200, 205), width=int(8 * k))
    # cinturón / cintura
    d.rounded_rectangle(B(236, 1750, 764, 1830), int(30 * k), fill=JEANS_D, outline=LINE, width=int(5 * k))
    # torso más estrecho que el busto, para que la figura completa tenga proporciones normales
    d.polygon(P([(172, 1120), (828, 1120), (768, 1790), (232, 1790)]), fill=SHIRT, outline=LINE, width=int(6 * k))
    d.rounded_rectangle(B(170, 925, 830, 1300), int(150 * k), fill=SHIRT, outline=LINE, width=int(6 * k))
    d.rectangle(B(176, 1110, 824, 1305), fill=SHIRT)
    d.polygon(P([(178, 1125), (822, 1125), (763, 1784), (237, 1784)]), fill=SHIRT)
    d.line(P([(250, 1760), (750, 1760)]), fill=SHIRT_D, width=int(10 * k))
    det = OUTFIT["detail"]
    if det == "hoodie":
        d.rounded_rectangle(B(330, 1500, 670, 1700), int(30 * k), outline=SHIRT_D, width=int(8 * k))   # bolsillo canguro
    elif det == "sweater":
        for j in range(9): d.line(P([(245 + j * 64, 1730), (245 + j * 64, 1780)]), fill=SHIRT_D, width=int(6 * k))
    elif det == "logo":
        from PIL import ImageFont
        f = ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "DejaVuSansMono-Bold.ttf"), int(120 * k))
        d.text(((500 + OX) * k, 1330 * k), "</>", font=f, fill=(57, 230, 120), anchor="mm")
    elif det == "shirt":
        d.line(P([(500, 1110), (500, 1740)]), fill=SHIRT_D, width=int(5 * k))
        for j in range(4): d.ellipse(B(492, 1300 + j * 90, 508, 1316 + j * 90), fill=(245, 245, 245), outline=LINE, width=int(2 * k))
    return im.resize((int(BW * scale), int(BH * scale)), Image.LANCZOS)

def _ik(S, T, side):
    dx, dy = T[0] - S[0], T[1] - S[1]; dist = math.hypot(dx, dy)
    dist = max(abs(L1 - L2) + 2, min(L1 + L2 - 2, dist))
    phi = math.atan2(dy, dx)
    a = math.acos(max(-1, min(1, (L1 ** 2 + dist ** 2 - L2 ** 2) / (2 * L1 * dist))))
    cands = [(S[0] + L1 * math.cos(phi + s * a), S[1] + L1 * math.sin(phi + s * a)) for s in (1, -1)]
    E = max(cands, key=lambda e: side * (e[0] - S[0]) + .6 * (e[1] - S[1]))
    ang = math.atan2(T[1] - E[1], T[0] - E[0])
    W = (E[0] + L2 * math.cos(ang), E[1] + L2 * math.sin(ang))
    return E, W, ang

def _rot(p, a): return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))

def _hand(d, Wp, fang, shape, side, n, tf):
    """Mano en la muñeca Wp (px del lienzo 2x), dirección del antebrazo fang. tf = escala diseño->px."""
    up = -math.pi / 2; tf = tf * 1.35
    C = (Wp[0] + math.cos(fang) * 42 * tf, Wp[1] + math.sin(fang) * 42 * tf)
    lw = max(2, int(5 * tf)); fw = int(24 * tf)
    def finger(base_ang, length, off=(0, 0), width=fw):
        bx, by = C[0] + off[0] * tf, C[1] + off[1] * tf
        ex, ey = bx + math.cos(base_ang) * length * tf, by + math.sin(base_ang) * length * tf
        d.line([(bx, by), (ex, ey)], fill=LINE, width=width + 2 * lw)
        d.ellipse((ex - (width / 2 + lw), ey - (width / 2 + lw), ex + width / 2 + lw, ey + width / 2 + lw), fill=LINE)
        d.line([(bx, by), (ex, ey)], fill=SKIN, width=width)
        d.ellipse((ex - width / 2, ey - width / 2, ex + width / 2, ey + width / 2), fill=SKIN)
    def palm(r=46):
        d.ellipse((C[0] - r * tf - lw, C[1] - r * tf - lw, C[0] + r * tf + lw, C[1] + r * tf + lw), fill=LINE)
        d.ellipse((C[0] - r * tf, C[1] - r * tf, C[0] + r * tf, C[1] + r * tf), fill=SKIN)
    if shape == "open":
        o = fang if tf else 0
        for k_, da in enumerate((-.42, -.14, .14, .4)):
            finger(o + da, 58 + (8 if k_ in (1, 2) else 0), (math.cos(o + da) * 22, math.sin(o + da) * 22))
        finger(o - side * 1.25, 40, (math.cos(o - side * 1.1) * 26, math.sin(o - side * 1.1) * 26), int(26 * tf))
        palm(46)
    elif shape == "palmup":
        C = (Wp[0] + math.cos(up) * 30 * tf, Wp[1] + math.sin(up) * 30 * tf)
        for k_, da in enumerate((-.45, -.15, .15, .45)):
            a = up + side * .35 + da
            finger(a, 52, (math.cos(a) * 26, math.sin(a) * 26))
        finger(up + side * 1.3, 38, (side * 30, 6), int(26 * tf))
        palm(46)
    elif shape == "point":
        # señalar en diagonal hacia arriba y afuera (hacia el visual), nunca un dedo vertical
        o = up + side * .8
        palm(46)
        d.line([(C[0] - side * 30 * tf, C[1] + 6 * tf), (C[0] + side * 6 * tf, C[1] - 8 * tf)], fill=LINE, width=int(26 * tf) + 2 * lw)
        d.line([(C[0] - side * 30 * tf, C[1] + 6 * tf), (C[0] + side * 6 * tf, C[1] - 8 * tf)], fill=SKIN, width=int(26 * tf))
        finger(o, 78, (math.cos(o) * 28, math.sin(o) * 28))
    elif shape == "count":
        # contar como en España: 1 = pulgar, 2 = pulgar + índice, 3 = pulgar + índice + corazón...
        n_ = max(1, min(5, n)); palm(46)
        finger(up - side * .9, 48, (-side * 34, -6), int(26 * tf))
        for j in range(n_ - 1):
            a = up - side * .25 + side * .22 * j
            finger(a, 70 - 5 * abs(j - 1), (-side * 14 + side * 20 * j, -30))
        for j in range(n_ - 1, 4):
            px = C[0] + (-side * 14 + side * 20 * j) * tf
            d.arc((px - 13 * tf, C[1] - 50 * tf, px + 13 * tf, C[1] - 20 * tf), 180, 360, fill=SKIN_DD, width=lw)
    elif shape == "thumb":
        palm(44); finger(up, 52, (side * -16, -28), int(26 * tf))
    else:   # fist
        palm(44)
        for j in range(3): d.arc((C[0] - 30 * tf, C[1] - (26 - j * 16) * tf, C[0] + 30 * tf, C[1] + (-8 + j * 16) * tf), 200, 340, fill=SKIN_DD, width=lw)

def _arm(d, S, T, side, shape, n, k, ox=OX):
    E, W, fang = _ik(S, T, side)
    P = lambda p: ((p[0] + ox) * k, p[1] * k)
    s, e, w = P(S), P(E), P(W)
    lw = int(5 * k)
    # antebrazo (piel)
    long_ = OUTFIT["long"]; fc = SHIRT if long_ else SKIN; fwid = 104 if long_ else 88
    d.line([e, w], fill=LINE, width=int(fwid * k) + 2 * lw); d.line([e, w], fill=fc, width=int(fwid * k))
    for c, r in ((w, fwid / 2), (e, fwid / 2)):
        d.ellipse((c[0] - r * k, c[1] - r * k, c[0] + r * k, c[1] + r * k), fill=fc)
    if long_:   # puño
        d.ellipse((w[0] - 50 * k, w[1] - 50 * k, w[0] + 50 * k, w[1] + 50 * k), fill=SHIRT_D)
    # brazo: manga corta hasta la mitad, luego piel
    mid = (s[0] + (e[0] - s[0]) * (1.0 if OUTFIT["long"] else .55), s[1] + (e[1] - s[1]) * (1.0 if OUTFIT["long"] else .55))
    if not OUTFIT["long"]:
        d.line([mid, e], fill=LINE, width=int(94 * k) + 2 * lw); d.line([mid, e], fill=SKIN, width=int(94 * k))
        d.ellipse((e[0] - 46 * k, e[1] - 46 * k, e[0] + 46 * k, e[1] + 46 * k), fill=SKIN)
    else:
        d.line([s, e], fill=LINE, width=int(120 * k) + 2 * lw); d.line([s, e], fill=SHIRT, width=int(120 * k))
        d.ellipse((e[0] - 58 * k, e[1] - 58 * k, e[0] + 58 * k, e[1] + 58 * k), fill=SHIRT)
    d.line([s, mid], fill=LINE, width=int(140 * k) + 2 * lw); d.line([s, mid], fill=SHIRT, width=int(140 * k))
    d.ellipse((s[0] - 70 * k, s[1] - 70 * k, s[0] + 70 * k, s[1] + 70 * k), fill=SHIRT)
    _hand(d, w, fang, shape, side, n, k)

# ---------- gestos ----------
# Objetivo de la muñeca (coords de diseño) + forma de la mano, para cada brazo (izq. de pantalla, dcha.)
IDLE_L, IDLE_R = ((205, 1680), "fist"), ((795, 1680), "fist")
GESTURES = {
    "idle":    lambda t, lv: (IDLE_L, IDLE_R),
    "explain": lambda t, lv: (((360 + 25 * math.sin(t * 5.1) * (.4 + lv), 1300 + 18 * math.sin(t * 3.3)), "open"),
                              ((640 - 25 * math.sin(t * 4.3 + 1) * (.4 + lv), 1290 + 18 * math.sin(t * 3.7 + 2)), "open")),
    "onehand": lambda t, lv: (IDLE_L, ((760 + 30 * math.sin(t * 4.7) * (.4 + lv), 1170 + 25 * math.sin(t * 3.1)), "open")),
    "onehandL": lambda t, lv: (((240 - 30 * math.sin(t * 4.4) * (.4 + lv), 1170 + 25 * math.sin(t * 2.9)), "open"), IDLE_R),
    "point":   lambda t, lv: (IDLE_L, ((1030 + 8 * math.sin(t * 6), 860 + 8 * math.sin(t * 5)), "point")),
    "pointL":  lambda t, lv: (((-30 + 8 * math.sin(t * 6), 860), "point"), IDLE_R),
    "wave":    lambda t, lv: (IDLE_L, ((960 + 60 * math.sin(t * 9), 600), "open")),
    "think":   lambda t, lv: (((660, 1360), "fist"), ((585 + 4 * math.sin(t * 2), 935), "fist")),
    "idea":    lambda t, lv: (IDLE_L, ((1000, 800 + 10 * math.sin(t * 4)), "open")),
    "shrug":   lambda t, lv: (((0 + 10 * math.sin(t * 3), 1120), "palmup"), ((1000 - 10 * math.sin(t * 3), 1120), "palmup")),
    "thumb":   lambda t, lv: (IDLE_L, ((700, 1180 + 10 * math.sin(t * 5)), "thumb")),
}
def count_gesture(n):
    return lambda t, lv: (IDLE_L, ((1010, 830 + 8 * math.sin(t * 4)), ("count", n)))

def gesture_timeline(plan):
    """Elige gestos por escena a partir del guion. Cada escena puede forzarlo con "gesture"."""
    tl = []; step = 0
    for i, p in enumerate(plan):
        sc = p["sc"]; st, du = p["start"], p["dur"]
        say = sc.get("say", ""); card = sc.get("card") or {}; vis = (sc.get("visual") or {}).get("type")
        if sc.get("step"): step += 1
        g = sc.get("gesture")
        if g:
            tl.append((st, g)); continue
        if i == 0:
            tl += [(st, "wave"), (st + min(1.3, du * .5), "explain")]
        elif "HIP" in card.get("tag", "").upper():
            tl += [(st, "think"), (st + du * .55, "idea")]
        elif "?" in say:
            tl += [(st, "onehand"), (st + max(0, du - 2.2), "shrug")]
        elif sc.get("step"):
            tl += [(st, ("count", step)), (st + du * .6, "explain")]
        elif vis in ("stat", "progress", "grid", "window", "terminal") or card or sc.get("image"):
            pt = "pointL" if p.get("side", -1) > 0 else "point"     # señala hacia donde está el visual
            tl += [(st, pt), (st + du * .6, "onehandL" if pt == "pointL" else "onehand")]
        else:
            tl.append((st, ["explain", "onehand", "thumb" if i % 5 == 3 else "onehandL"][i % 3]))
    return tl

def _pose(g, t, lv):
    if isinstance(g, tuple): return count_gesture(g[1])(t, lv)
    return GESTURES.get(g, GESTURES["explain"])(t, lv)

class Body:
    """Figura completa a una escala dada. frame(gt) -> RGBA del lienzo BW x BH * scale."""
    def __init__(self, scale, plan, mouth, lev, fps):
        self.k = scale; self.statics = {st: _body_static(scale, st) for st in (-1, 0, 1)}
        self.heads = sprites(int(1000 * scale), shoulders=False); self.tl = gesture_timeline(plan)
        self.mouth, self.lev, self.fps = mouth, lev, fps
    def _targets(self, gt, lv):
        tl = self.tl; cur = max([j for j, (s, _) in enumerate(tl) if s <= gt], default=0)
        A = _pose(tl[cur][1], gt, lv)
        if cur == 0: return A, 1.0
        B = _pose(tl[cur - 1][1], gt, lv)
        x = min(1.0, (gt - tl[cur][0]) / .35); x = 1 - (1 - x) ** 3
        mix = []
        for (ta, sa), (tb, sb) in zip(A, B):
            mix.append(((tb[0] + (ta[0] - tb[0]) * x, tb[1] + (ta[1] - tb[1]) * x), sa if x > .5 else sb))
        return mix, x
    def frame(self, gt, stride=0):
        fi = min(len(self.mouth) - 1, int(round(gt * self.fps))); lv = float(self.lev[fi])
        im = self.statics[stride].copy()
        head, _, _ = frame(self.heads, self.mouth[fi], gt, lv)
        im.alpha_composite(head, (int(OX * self.k), int(-2 * self.k * (1 + math.sin(gt * 1.3)))))
        (tL, sL), (tR, sR) = self._targets(gt, lv)[0]
        # brazos a 2x solo en su recuadro
        pts = [SH_L, SH_R, tL, tR]
        x0 = (min(p[0] for p in pts) - 200 + OX) * self.k; y0 = (min(p[1] for p in pts) - 200) * self.k
        x1 = (max(p[0] for p in pts) + 200 + OX) * self.k; y1 = (max(p[1] for p in pts) + 200) * self.k
        x0, y0 = max(0, int(x0)), max(0, int(y0)); x1, y1 = min(im.width, int(x1)), min(im.height, int(y1))
        if x1 <= x0 or y1 <= y0: return im
        k2 = self.k * SS
        lay = Image.new("RGBA", ((x1 - x0) * SS, (y1 - y0) * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        shift = lambda p: (p[0] + OX - x0 / self.k, p[1] - y0 / self.k)
        for S, T, side, sh in ((SH_L, tL, -1, sL), (SH_R, tR, 1, sR)):
            shape, n = (sh[0], sh[1]) if isinstance(sh, tuple) else (sh, 0)
            Sx, Tx = shift(S), shift(T)
            _arm(d, Sx, Tx, side, shape, n, k2, ox=0)
        im.alpha_composite(lay.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
        return im
