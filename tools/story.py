"""Estilo "story" (explicativo, tipo TikTok de divulgación): fondo oscuro de cine con brillo de color,
un elemento visual protagonista por escena (icono 3D, ventana de app, terminal, barra de progreso,
cuadrícula, cifra gigante), tarjeta de dato, contador X/N y subtítulos pequeños sincronizados con la voz.

Spec (spec["style"] = "story"):
{
 "style": "story", "seed": 3, "accent": "orange"|"cyan"|"green"|"red"|"violet",
 "counter": {"total": 6, "label": "pasos"}            (opcional: "✓ 3/6" arriba a la izquierda)
 "cover": {...}                                        (portada, igual que en el estilo normal)
 "scenes": [ {
    "say": "Te llega un *correo*.",                    (lo que dice la voz; *palabra* = resaltada en el subtítulo)
    "visual": {"type": "hero", "icon": "zip", "label": "42 KB"}
            | {"type": "window", "title": "Bandeja de entrada", "rows": ["Facturación | Facturas de diciembre", "Lucía | ¿Cena el viernes?"], "highlight": 0}
            | {"type": "terminal", "title": "cmd", "lines": ["> ping 8.8.8.8", "Tiempo de espera agotado"]}
            | {"type": "progress", "title": "Disco (C:)", "from": 12, "to": 98, "unit": "%", "label": "Descomprimiendo..."}
            | {"type": "grid", "n": 16, "icon": "zip", "label": "256 zips"}
            | {"type": "stat", "value": "4.503.600 GB", "label": "más de 4 millones de gigas"},
    "card": {"tag": "SIN PARCHE", "value": "72 h", "sub": "para actualizar"},   (opcional)
    "step": true                                       (opcional: suma 1 al contador en esta escena)
 } ]
}
Iconos: zip, file, mail, router, server, phone, laptop, shield, lock, chip, wifi, satellite, globe, cloud, cable, antenna, warning.

EXPERIMENTO DE FORMATOS (diciembre 2026; al final de mes se compara cuál funciona mejor).
Elige la variante según el día del mes (hora de Madrid) y pon "variant": "A", "B" o "C" en el spec:
- Día % 3 == 0 -> "A" CORTO: 25-35 s, 5-6 escenas, una sola idea muy directa.
- Día % 3 == 1 -> "B" LARGO: 62-75 s (más de 1 minuto: es lo que paga TikTok), 10-13 escenas,
  más contexto y un segundo dato sorprendente antes de la hipótesis.
- Día % 3 == 2 -> "C" LISTA: "3 cosas que..." / "3 claves de...", con "counter": {"total": 3} y "step": true
  en cada punto; 40-55 s.
(Esto manda sobre la duración "30-50 s" que diga la tarea.) En el texto de YouTube/TikTok no menciones la variante.

ESTRUCTURA DE RETENCIÓN (desde el 17 dic 2026; manda sobre la "estructura orientativa" de la tarea).
Los vídeos no mueren por el algoritmo, mueren en el primer segundo y medio (visualización media en TikTok: ~5 s).
1. GANCHO (escena 1, lo primero que se oye y se ve): máx. 10-12 palabras, sin contexto ni saludo ni "Hoy os cuento".
   Empieza por lo más sorprendente o por un choque con lo que la gente cree ("Tu wifi nació buscando agujeros negros.").
   Visual fuerte desde el fotograma 1: "stat" con la cifra o "hero" con label provocador. Nada de "hero" genérico.
2. BUCLES ABIERTOS EN CADENA: cada 2-3 escenas abre una intriga que se resuelve más adelante y, al cerrarla, abre otra
   ("Pero eso no fue lo más raro.", "Y aquí viene el problema.", "La solución salió de donde nadie miraba.").
   Escríbelas como afirmaciones; como mucho UNA pregunta abierta a mitad (de qué/por qué/cómo, nunca de sí/no,
   p. ej. "¿Y por qué nadie lo había hecho antes?"), separada al menos 3 escenas de la pregunta final.
3. FINAL QUE ENLAZA CON EL PRINCIPIO: la última frase antes de la pregunta retoma las palabras del gancho, para que
   al repetirse el vídeo suene a continuación (gancho "Tu wifi nació buscando agujeros negros." → cierre
   "Así que la próxima vez que te conectes, acuérdate: todo empezó buscando agujeros negros.").
   Después, la pregunta final y "Te leo en comentarios" en una escena muy corta (máx. 2 s).
4. ALGO PARA ENVIAR: incluye un dato que den ganas de mandarle a alguien (útil, sorprendente o para picar a un amigo),
   y en el texto de TikTok cierra con una llamada a compartir concreta: "Mándaselo a quien todavía apaga el router
   para arreglarlo todo." (una frase, antes de los hashtags; varía el destinatario según el tema).
El titular de la portada ("cover.title") y la frase del gancho deben decir lo mismo con palabras distintas.

CONSEJOS DE GUION (la voz lee todo el guion seguido, como un texto):
- Escribe como se habla: frases cortas pero completas, unidas con naturalidad ("Y en Bilbao, se mete bajo el mar.").
- Preguntas: UNA sola, al final, completa y natural (6-12 palabras), p. ej. "¿Tú cambiarías de operadora por esto?".
  Evita coletillas sueltas tipo "¿Lo sabías?", "¿Real?" o "¿Y tú?" y nunca dos preguntas seguidas: la voz las entona raro.
- Nada de exclamaciones en cadena ni frases de una sola palabra ("Increíble."): suenan forzadas.
- Anglicismos y marcas se escriben bien (Orange, WhatsApp, WiFi); tools/lexicon.json dice cómo pronunciarlos.
  Si usas una palabra inglesa que no está, añádela al lexicon (clave = como se escribe, valor = cómo se lee en español).
"""
import os, re, subprocess, tempfile, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import make_short as M
import captions as CAP

W, H, FPS = M.W, M.H, M.FPS
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
ACC = {"orange": (255, 154, 31), "cyan": (0, 214, 255), "green": (57, 230, 120), "red": (255, 70, 80), "violet": (170, 110, 255)}
BG = (9, 9, 12)
PANEL = (26, 26, 32)
WHITE = (245, 245, 248)
GREY = (150, 150, 162)

_fc = {}
def mono(s, bold=False):
    k = ("m", s, bold)
    if k not in _fc:
        from PIL import ImageFont
        _fc[k] = ImageFont.truetype(os.path.join(FD, "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"), int(s))
    return _fc[k]
F = M.font

def clamp(x): return max(0.0, min(1.0, x))
def ease(t): return M.ease_out(clamp(t))
def pop(t): return M.back_out(clamp(t), 2.0)

def background(acc, seed):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * rng.uniform(.35, .65), H * rng.uniform(.45, .6)
    r = np.sqrt((x - cx) ** 2 + ((y - cy) * .8) ** 2) / (W * .75)
    g = np.clip(1 - r, 0, 1) ** 2.2
    img = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32)
    img += g[..., None] * np.array(acc, np.float32) * .28
    # vignette
    v = np.clip(1 - (np.sqrt((x - W / 2) ** 2 + (y - H / 2) ** 2) / (H * .62)) ** 3, .25, 1)
    img *= v[..., None]
    # fine grain
    img += rng.normal(0, 2.2, img.shape)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

# ---------------- icons (drawn big, centre cx,cy, size s) ----------------
def icon(d, kind, cx, cy, s, acc, t):
    a = acc; w = max(4, int(s * .035)); lw = (255, 255, 255)
    def rr(x0, y0, x1, y1, r, fill=None, outline=None, width=w):
        d.rounded_rectangle((cx + x0 * s, cy + y0 * s, cx + x1 * s, cy + y1 * s), int(r * s), fill=fill, outline=outline, width=width)
    def el(x0, y0, x1, y1, fill=None, outline=None, width=w):
        d.ellipse((cx + x0 * s, cy + y0 * s, cx + x1 * s, cy + y1 * s), fill=fill, outline=outline, width=width)
    def ln(pts, fill=lw, width=w):
        d.line([(cx + px * s, cy + py * s) for px, py in pts], fill=fill, width=width, joint="curve")
    blink = lambda k: (0.5 + 0.5 * math.sin(t * 9 + k * 1.7)) > .35
    if kind in ("zip", "file"):
        d.polygon([(cx - .36 * s, cy - .5 * s), (cx + .2 * s, cy - .5 * s), (cx + .36 * s, cy - .34 * s), (cx + .36 * s, cy + .5 * s), (cx - .36 * s, cy + .5 * s)], fill=(236, 236, 240))
        d.polygon([(cx + .2 * s, cy - .5 * s), (cx + .2 * s, cy - .34 * s), (cx + .36 * s, cy - .34 * s)], fill=(200, 200, 206))
        if kind == "zip":
            for k in range(9):
                yy = -.46 + k * .065
                d.rectangle((cx - .05 * s, cy + yy * s, cx + .05 * s, cy + (yy + .035) * s), fill=a if k % 2 else (90, 70, 40))
            rr(-.07, .14, .07, .3, .02, fill=a)
            rr(-.2, .34, .2, .44, .03, fill=(30, 30, 36)); d.text((cx, cy + .39 * s), "ZIP", font=F("Black", .08 * s), fill=lw, anchor="mm")
        else:
            for k in range(5): rr(-.24, -.25 + k * .13, .24 - (k == 4) * .18, -.2 + k * .13, .02, fill=(190, 190, 198))
    elif kind == "mail":
        rr(-.48, -.32, .48, .32, .05, fill=(236, 236, 240))
        d.polygon([(cx - .48 * s, cy - .3 * s), (cx, cy + .06 * s), (cx + .48 * s, cy - .3 * s)], fill=(205, 205, 212))
        el(.3, -.44, .54, -.2, fill=a); d.text((cx + .42 * s, cy - .32 * s), "1", font=F("Black", .14 * s), fill=lw, anchor="mm")
    elif kind == "router":
        for k, x in enumerate((-.3, .3)): ln([(x, -.05), (x + (.06 if x > 0 else -.06), -.48)], width=int(w * 1.6), fill=(210, 210, 218))
        rr(-.5, -.08, .5, .28, .08, fill=(40, 40, 48), outline=(90, 90, 100))
        for k in range(6):
            col = a if blink(k) else (70, 70, 80)
            el(-.38 + k * .13, .06, -.33 + k * .13, .11, fill=col, width=1)
        for k in range(3):   # wifi arcs
            r = .18 + k * .12
            d.arc((cx - r * s, cy - (.62 + r) * s + .15 * s, cx + r * s, cy - (.62 - r) * s + .15 * s), 220, 320, fill=a if blink(k + 7) else (80, 80, 90), width=w)
    elif kind == "server":
        for k in range(5):
            y0 = -.5 + k * .205
            rr(-.36, y0, .36, y0 + .17, .03, fill=(38, 38, 46), outline=(85, 85, 96))
            for j in range(3): el(-.3 + j * .07, y0 + .065, -.26 + j * .07, y0 + .105, fill=a if blink(k * 3 + j) else (60, 60, 70), width=1)
            for j in range(4): d.rectangle((cx + (.06 + j * .07) * s, cy + (y0 + .05) * s, cx + (.1 + j * .07) * s, cy + (y0 + .12) * s), fill=(25, 25, 30))
    elif kind in ("phone", "laptop"):
        if kind == "phone":
            rr(-.26, -.5, .26, .5, .07, fill=(30, 30, 36), outline=(120, 120, 130))
            rr(-.22, -.42, .22, .42, .04, fill=a)
            for k in range(4): rr(-.16, -.3 + k * .16, .16, -.22 + k * .16, .02, fill=(255, 255, 255, 140) if False else (255, 230, 200))
        else:
            rr(-.46, -.34, .46, .22, .04, fill=(30, 30, 36), outline=(120, 120, 130)); rr(-.41, -.29, .41, .17, .02, fill=a)
            d.polygon([(cx - .56 * s, cy + .3 * s), (cx + .56 * s, cy + .3 * s), (cx + .48 * s, cy + .22 * s), (cx - .48 * s, cy + .22 * s)], fill=(170, 170, 180))
    elif kind in ("shield", "lock"):
        if kind == "shield":
            d.polygon([(cx, cy - .5 * s), (cx + .4 * s, cy - .34 * s), (cx + .34 * s, cy + .18 * s), (cx, cy + .5 * s), (cx - .34 * s, cy + .18 * s), (cx - .4 * s, cy - .34 * s)], fill=a)
            ln([(-.16, 0), (-.03, .14), (.2, -.14)], width=int(w * 1.8), fill=lw)
        else:
            d.arc((cx - .22 * s, cy - .5 * s, cx + .22 * s, cy - .02 * s), 180, 360, fill=(210, 210, 218), width=int(w * 1.8))
            ln([(-.22, -.26), (-.22, -.08)], width=int(w * 1.8), fill=(210, 210, 218)); ln([(.22, -.26), (.22, -.08)], width=int(w * 1.8), fill=(210, 210, 218))
            rr(-.36, -.1, .36, .46, .06, fill=a); el(-.05, .08, .05, .18, fill=(30, 20, 10)); rr(-.025, .14, .025, .3, .01, fill=(30, 20, 10))
    elif kind == "chip":
        rr(-.3, -.3, .3, .3, .05, fill=(40, 40, 48), outline=a)
        rr(-.16, -.16, .16, .16, .03, fill=a)
        for k in range(5):
            o = -.24 + k * .12
            for (x0, y0, x1, y1) in ((o - .02, -.44, o + .02, -.3), (o - .02, .3, o + .02, .44), (-.44, o - .02, -.3, o + .02), (.3, o - .02, .44, o + .02)):
                d.rectangle((cx + x0 * s, cy + y0 * s, cx + x1 * s, cy + y1 * s), fill=(200, 200, 210))
    elif kind == "wifi":
        for k in range(4):
            r = .1 + k * .14
            d.arc((cx - r * s, cy - r * s + .2 * s, cx + r * s, cy + r * s + .2 * s), 220, 320, fill=a if blink(k) else (90, 90, 100), width=int(w * 1.6))
        el(-.05, .15, .05, .25, fill=a)
    elif kind == "satellite":
        rot = math.sin(t * .8) * .15
        rr(-.14, -.14, .14, .14, .03, fill=(210, 210, 218))
        for sg in (-1, 1):
            rr(sg * .18 - (.34 if sg > 0 else 0) * 0 + (0 if sg > 0 else -.34), -.12, sg * .18 + (.34 if sg > 0 else 0), .12, .01, fill=a)
        ln([(0, .14), (0, .3)], fill=(210, 210, 218)); d.arc((cx - .12 * s, cy + .26 * s, cx + .12 * s, cy + .46 * s), 180, 360, fill=(210, 210, 218), width=w)
    elif kind in ("globe", "cable"):
        el(-.45, -.45, .45, .45, fill=(20, 40, 60), outline=a, width=w)
        for k in (-.25, 0, .25): d.arc((cx - .45 * s, cy + (k - .1) * s, cx + .45 * s, cy + (k + .1) * s), 0, 360, fill=(60, 110, 140), width=max(2, w // 2))
        for k in (.15, .3, .45): d.ellipse((cx - k * s, cy - .45 * s, cx + k * s, cy + .45 * s), outline=(60, 110, 140), width=max(2, w // 2))
        if kind == "cable":
            ph = (t * .6) % 1
            pts = [(-.6, .1), (-.3, .25), (0, .15), (.3, .3), (.6, .1)]
            ln(pts, fill=a, width=int(w * 1.6))
            px = -.6 + 1.2 * ph; el(px - .03, .17 - .03, px + .03, .17 + .03, fill=lw, width=1)
    elif kind == "cloud":
        for (x0, y0, r) in ((-.25, .05, .22), (.05, -.08, .3), (.3, .08, .2)): el(x0 - r, y0 - r, x0 + r, y0 + r, fill=(230, 230, 236), width=1)
        rr(-.45, .02, .5, .28, .12, fill=(230, 230, 236))
        ln([(0, .45), (0, .15)], fill=a, width=int(w * 1.6)); ln([(-.08, .25), (0, .15), (.08, .25)], fill=a, width=int(w * 1.6))
    elif kind == "antenna":
        ln([(0, -.3), (-.25, .5)], fill=(210, 210, 218), width=int(w * 1.4)); ln([(0, -.3), (.25, .5)], fill=(210, 210, 218), width=int(w * 1.4))
        for k in range(4): ln([(-.06 - k * .05, -.1 + k * .18), (.06 + k * .05, -.1 + k * .18)], fill=(180, 180, 190))
        el(-.05, -.36, .05, -.26, fill=a)
        for k in range(3):
            r = .15 + k * .11; ph = (t * 1.5 - k * .3) % 1
            d.arc((cx - r * s, cy - (.31 + r) * s, cx + r * s, cy - (.31 - r) * s), 300, 60, fill=a if ph < .6 else (80, 80, 90), width=w)
            d.arc((cx - r * s, cy - (.31 + r) * s, cx + r * s, cy - (.31 - r) * s), 120, 240, fill=a if ph < .6 else (80, 80, 90), width=w)
    elif kind == "warning":
        d.polygon([(cx, cy - .46 * s), (cx + .48 * s, cy + .38 * s), (cx - .48 * s, cy + .38 * s)], fill=a)
        rr(-.035, -.18, .035, .14, .02, fill=(30, 20, 10)); el(-.04, .2, .04, .28, fill=(30, 20, 10))
    else:
        el(-.4, -.4, .4, .4, fill=a)

# ---------------- visual blocks ----------------
def window(lay, x0, y0, x1, y1, title, acc, k):
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x0, y0, x1, y1), 28, fill=PANEL + (245,), outline=(60, 60, 70), width=2)
    d.rounded_rectangle((x0, y0, x1, y0 + 74), 28, fill=(36, 36, 44)); d.rectangle((x0, y0 + 46, x1, y0 + 74), fill=(36, 36, 44))
    for j, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse((x0 + 30 + j * 36, y0 + 25, x0 + 54 + j * 36, y0 + 49), fill=c)
    d.text(((x0 + x1) / 2, y0 + 37), title, font=F("SemiBold", 32), fill=GREY, anchor="mm")
    return d

def draw_visual(fr, v, t, dur, acc, step_n=None):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    typ = v.get("type", "hero"); cy = H * .56; k = ease(t / .45)
    if typ == "hero":
        s = 640 * (.6 + .4 * pop(t / .5)) * (1 + .02 * math.sin(t * 2.2))
        icon(d, v.get("icon", "globe"), W / 2, cy + math.sin(t * 1.6) * 14, s, acc, t)
        if v.get("label"):
            kl = pop((t - .35) / .35)
            if kl > 0:
                f = F("Black", 64); tw = d.textlength(v["label"], font=f)
                x, y = W / 2 + 250, cy + 230
                d.rounded_rectangle((x - tw / 2 - 26, y - 44, x + tw / 2 + 26, y + 44), 22, fill=(20, 20, 26), outline=acc, width=4)
                d.text((x, y), v["label"], font=f, fill=WHITE, anchor="mm")
    elif typ == "window":
        x0, x1 = 90, W - 90; rows = v.get("rows", [])[:6]; hh = 170 + len(rows) * 132
        y0 = cy - hh / 2 + (1 - k) * 120
        window(lay, x0, y0, x1, y0 + hh, v.get("title", ""), acc, k)
        for j, r in enumerate(rows):
            kj = ease((t - .25 - j * .12) / .3)
            if kj <= 0: continue
            parts = [p.strip() for p in r.split("|")]
            yy = y0 + 110 + j * 132 + (1 - kj) * 30
            hl = v.get("highlight") == j
            if hl: d.rounded_rectangle((x0 + 20, yy - 10, x1 - 20, yy + 112), 20, fill=acc + (40,), outline=acc, width=3)
            d.ellipse((x0 + 44, yy + 18, x0 + 110, yy + 84), fill=acc if hl else (70, 70, 84))
            d.text((x0 + 77, yy + 51), parts[0][:1].upper(), font=F("Black", 34), fill=WHITE, anchor="mm")
            d.text((x0 + 136, yy + 14), parts[0], font=F("Bold", 38), fill=WHITE)
            if len(parts) > 1: d.text((x0 + 136, yy + 60), parts[1], font=F("Medium", 32), fill=GREY)
    elif typ == "terminal":
        x0, x1 = 80, W - 80; lines = v.get("lines", [])[:9]; hh = 200 + len(lines) * 74
        y0 = cy - hh / 2 + (1 - k) * 120
        window(lay, x0, y0, x1, y0 + hh, v.get("title", "terminal"), acc, k)
        d.rectangle((x0 + 2, y0 + 74, x1 - 2, y0 + hh - 28), fill=(12, 12, 14))
        chars = max(0, (t - .25) * 60); used = 0
        for j, ln in enumerate(lines):
            n = int(min(len(ln), chars - used)); used += len(ln) + 6
            if n <= 0: break
            col = (120, 255, 150) if ln.startswith((">", "$", "#")) else (215, 215, 220)
            if re.search(r"(?i)error|fail|denied|agotado|timeout|alerta|warning|infect", ln): col = ACC["red"]
            d.text((x0 + 40, y0 + 110 + j * 74), ln[:n], font=mono(38, ln.startswith((">", "$", "#"))), fill=col)
            if n < len(ln) and int(t * 3) % 2 == 0:
                cxp = x0 + 40 + d.textlength(ln[:n], font=mono(38)); d.rectangle((cxp + 4, y0 + 112 + j * 74, cxp + 26, y0 + 152 + j * 74), fill=(120, 255, 150))
    elif typ == "progress":
        x0, x1 = 90, W - 90; y0 = cy - 230 + (1 - k) * 120
        window(lay, x0, y0, x1, y0 + 460, v.get("title", ""), acc, k)
        p = v.get("from", 0) + (v.get("to", 100) - v.get("from", 0)) * ease((t - .3) / max(.6, dur - 1.2))
        unit = v.get("unit", "%"); col = ACC["red"] if (unit == "%" and p > 85) else acc
        d.text((x0 + 50, y0 + 130), v.get("label", ""), font=F("Bold", 40), fill=WHITE)
        val = f"{p:.0f}{unit}" if unit == "%" else f"{p:,.0f} {unit}".replace(",", ".")
        d.text((x1 - 50, y0 + 130), val, font=F("Black", 44), fill=col, anchor="ra")
        d.rounded_rectangle((x0 + 50, y0 + 230, x1 - 50, y0 + 290), 30, fill=(45, 45, 54))
        frac = clamp(p / (v.get("to", 100) if unit != "%" else 100))
        d.rounded_rectangle((x0 + 50, y0 + 230, x0 + 50 + max(60, (x1 - x0 - 100) * frac), y0 + 290), 30, fill=col)
        if v.get("sub"): d.text((x0 + 50, y0 + 340), v["sub"], font=F("Medium", 34), fill=GREY)
    elif typ == "grid":
        n = int(v.get("n", 16)); cols = int(math.ceil(math.sqrt(n))); cell = min(150, 820 / cols); gw = cols * cell
        rows_ = int(math.ceil(n / cols)); gy0 = cy - rows_ * cell / 2 - 60
        shown = int(n * ease((t - .1) / max(.8, min(2.5, dur * .6))))
        for j in range(shown):
            r, c = divmod(j, cols)
            icon(d, v.get("icon", "file"), W / 2 - gw / 2 + c * cell + cell / 2, gy0 + r * cell + cell / 2, cell * .78, acc, t)
        if v.get("label"):
            ls = 76
            while ls > 36 and d.textlength(v["label"], font=F("Black", ls)) > W - 140: ls -= 4
            d.text((W / 2, gy0 + rows_ * cell + 90), v["label"], font=F("Black", ls), fill=WHITE, anchor="mm")
    elif typ == "stat":
        txt = v.get("value", ""); m = re.search(r"\d[\d.,]*", txt); kk = ease((t - .1) / 1.4)
        if m and not re.fullmatch(r"(18|19|20)\d\d", m.group(0)):
            raw = m.group(0); dec = "," in raw
            num = float(raw.replace(".", "").replace(",", "."))
            cur = num * kk
            s = (f"{cur:,.1f}" if dec else f"{cur:,.0f}").replace(",", "X").replace(".", ",").replace("X", ".")
            txt = txt[:m.start()] + s + txt[m.end():]
        size = 230
        while size > 90 and d.textlength(txt, font=F("Black", size)) > W - 120: size -= 10
        sc = .7 + .3 * pop(t / .4)
        d.text((W / 2, cy - 40), txt, font=F("Black", int(size * sc)), fill=acc, anchor="mm")
        if v.get("label"):
            ls = 54
            while ls > 32 and d.textlength(v["label"], font=F("Bold", ls)) > W - 140: ls -= 4
            d.text((W / 2, cy + size * .75), v["label"], font=F("Bold", ls), fill=WHITE, anchor="mm")
    glow = lay.filter(ImageFilter.GaussianBlur(26))
    g2 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g2.paste(glow, (0, 0), glow)
    return Image.alpha_composite(Image.alpha_composite(fr, Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 0)), g2, .55)), lay)

def draw_card(d, c, t, acc, y0=500, left=False):
    k = pop((t - .5) / .35)
    if k <= 0: return
    x1 = W - 60; tag, val, sub = c.get("tag", ""), c.get("value", ""), c.get("sub", "")
    fv = F("Black", 92); wv = max(d.textlength(val, font=fv), d.textlength(sub, font=F("Medium", 30)), d.textlength(tag, font=F("Black", 28)) + 30)
    x0 = x1 - wv - 60; dy = (1 - k) * -40
    if left: x0, x1 = 60, 60 + wv + 60
    d.rounded_rectangle((x0, y0 + dy, x1, y0 + 230 + dy), 18, fill=(245, 242, 235))
    tw = d.textlength(tag, font=F("Black", 28))
    d.rectangle((x0 + 28, y0 + 26 + dy, x0 + 28 + tw + 24, y0 + 66 + dy), fill=ACC["red"])
    d.text((x0 + 40, y0 + 46 + dy), tag, font=F("Black", 28), fill=(255, 255, 255), anchor="lm")
    d.text((x0 + 28, y0 + 84 + dy), val, font=fv, fill=(18, 18, 22))
    d.rectangle((x0 + 28, y0 + 176 + dy, x0 + 28 + d.textlength(val, font=fv) * min(1, k), y0 + 186 + dy), fill=acc)
    if sub: d.text((x0 + 28, y0 + 200 + dy), sub, font=F("Medium", 30), fill=(90, 90, 98))

def draw_sub(d, chunk, kk, acc):
    """Small subtitle at the top third: 1-3 words, highlighted word boxed in accent."""
    if not chunk: return
    size = 62
    while size > 40 and sum(d.textlength(w[0], font=F("Bold", size)) for w in chunk) + 120 > W - 120: size -= 4
    f = F("Bold", size); sp = d.textlength(" ", font=f)
    words = [w[0] for w in chunk]; widths = [d.textlength(w, font=f) for w in words]
    pad = [26 if c[1] else 0 for c in chunk]
    tw = sum(widths) + sp * (len(words) - 1) + 2 * sum(pad); x = W / 2 - tw / 2; y = H * .2 + (1 - ease(kk)) * 16
    for w, wd, c, pd in zip(words, widths, chunk, pad):
        x += pd
        if c[1]:
            d.rounded_rectangle((x - 12, y - 46, x + wd + 12, y + 44), 12, outline=acc, width=4)
            d.text((x, y), w, font=f, fill=WHITE, anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0))
        else:
            d.text((x, y), w, font=f, fill=WHITE, anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0))
        x += wd + sp + pd

def _hl(say_raw):
    return {CAP.norm(w) for g in re.findall(r"\*([^*]+)\*", say_raw) for w in g.split() if CAP.norm(w)}

def continuous_plan(scenes, tmpd, CD):
    """Narrate the whole script in ONE call (natural intonation instead of a fresh 'announcer' start per scene),
    then cut scenes and subtitles with the word timings. Returns [] if timings are unavailable."""
    says = []
    for sc in scenes:
        t = sc["say"].replace("*", "").strip()
        says.append(t if t[-1:] in ".?!…:;," else t + ".")
    full = " ".join(says); wav = os.path.join(tmpd, "voice.wav")
    ad = CAP.tts(full, wav)
    if not ad or not CAP.LAST_WORDS: return []
    toks = full.split(); mt = CAP.speakable(full).split()
    if len(mt) != len(toks): mt = toks
    owner = [i for i, t in enumerate(says) for _ in t.split()]
    wt, j = [None] * len(toks), 0
    for st, en, txt in CAP.LAST_WORDS:
        nb = CAP.norm(txt)
        if not nb: continue
        for k in range(j, min(j + 4, len(toks))):
            nt = CAP.norm(mt[k])
            if nt and (nt.startswith(nb) or nb.startswith(nt)):
                if wt[k] is None: wt[k] = st
                j = k + 1; break
    if sum(x is not None for x in wt) < len(toks) * .6: return []
    last = 0.0
    for k in range(len(wt)):          # fill gaps forward
        if wt[k] is None: wt[k] = last
        last = wt[k]
    first = [owner.index(i) for i in range(len(scenes))]
    starts = [0.0] + [max(0.0, wt[first[i]] - .12) for i in range(1, len(scenes))]
    plan, step = [], 0
    for i, sc in enumerate(scenes):
        end = starts[i + 1] if i + 1 < len(scenes) else ad + .7
        hl = _hl(sc["say"]); ch, times, cur, ct = [], [], [], 0
        for k in [k for k in range(len(toks)) if owner[k] == i]:
            w = toks[k]
            if not cur: ct = max(0.0, wt[k] - starts[i])
            cur.append((w, CAP.norm(w) in hl, WHITE))
            if len(cur) >= 3 or sum(len(x[0]) + 1 for x in cur) > 17 or w[-1] in ".?!,:;…":
                ch.append(cur); times.append(ct); cur = []
        if cur: ch.append(cur); times.append(ct)
        if sc.get("step"): step += 1
        plan.append(dict(sc=sc, ch=ch or [[]], times=times or [0.0], start=CD + starts[i], dur=max(.6, end - starts[i]),
                         wav=wav if i == 0 else None, step=step))
    return plan

# ---------------- formatos (se rotan para ver cuál funciona mejor) ----------------
# "story": el clásico (visual grande + subtítulo arriba), sin avatar.
# "pip": el clásico + Pablo en caricatura hablando en una burbuja abajo a la izquierda.
# "presenter": Pablo de cintura para arriba gesticulando (y cada 3 escenas de cuerpo entero); el visual arriba.
# "captions": subtítulos gigantes en el centro sobre el visual atenuado + Pablo abajo gesticulando.
# Los gestos salen solos del guion (avatar.gesture_timeline); una escena puede forzarlo con "gesture":
# wave, explain, onehand, point, think, idea, shrug, thumb.
FORMATS = ("story", "pip", "presenter", "captions")
AVX = 200   # desplazamiento del diseño en el lienzo del cuerpo (avatar.OX)

def plan_shots(plan):
    """Plano de cada escena según lo que se ve en pantalla:
    - visual con datos/ventana/terminal o tarjeta -> plano general (cuerpo entero) a un lado, señalando el visual,
      que se desplaza al otro lado; cambia de lado cada vez, así Pablo se mueve por la pantalla.
    - hipótesis -> primer plano (cara y hombros), pensando.
    - resto -> plano medio (de cintura para arriba) gesticulando."""
    side = -1
    for i, p in enumerate(plan):
        sc = p["sc"]; vis = (sc.get("visual") or {}).get("type"); card = sc.get("card") or {}
        if "HIP" in card.get("tag", "").upper(): shot = "close"
        elif i > 0 and (vis in ("window", "terminal", "progress", "grid", "stat") or card) and "?" not in sc.get("say", ""):
            shot = "wide"; side = -side
        else: shot = "medium"
        p["shot"], p["side"] = shot, side if shot == "wide" else 0
    last_x = W / 2
    for p in plan:
        if p["shot"] == "wide":
            p["from_x"], p["to_x"] = last_x, W / 2 + p["side"] * 330; last_x = p["to_x"]
        else: last_x = W / 2

OUTFIT_I = 0
def outfit_index(spec, outp):
    """Ropa del avatar: 6 conjuntos que rotan vídeo a vídeo (o "outfit": 0-5 en el spec)."""
    if "outfit" in spec: return int(spec["outfit"]) % 6
    import datetime
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})-(\d{4})", os.path.basename(outp))
    if not m: return int(spec.get("seed", 0)) % 6
    day = datetime.date(int(m[1]), int(m[2]), int(m[3])).toordinal()
    slot = {"0900": 0, "1400": 1, "1730": 2, "2100": 3}.get(m[4], 0)
    return (day * 4 + slot) % 6

def setup_avatar(fmt, plan, total):
    if fmt == "story": return None
    import avatar as AV
    AV.set_outfit(OUTFIT_I)
    width = {"pip": 430, "presenter": 820, "captions": 560}[fmt]
    segs = [(p["wav"], p["start"]) for p in plan if p["wav"]]
    mouth, lev = AV.mouth_track(segs, total, FPS)
    body = {}
    if fmt == "presenter":
        plan_shots(plan)
        body = {"medium": AV.Body(.56, plan, mouth, lev, FPS), "wide": AV.Body(.34, plan, mouth, lev, FPS),
                "close": AV.Body(.8, plan, mouth, lev, FPS)}
    if fmt == "captions": body = {"medium": AV.Body(.5, plan, mouth, lev, FPS)}
    mask = None
    if fmt == "pip":
        mask = Image.new("L", (360, 360), 0); ImageDraw.Draw(mask).ellipse((0, 0, 359, 359), fill=255)
    return dict(AV=AV, spr=AV.sprites(width), mouth=mouth, lev=lev, mask=mask, w=width, body=body,
                idx={id(p["sc"]): i for i, p in enumerate(plan)})

def _avatar_img(av, gt):
    k = min(len(av["mouth"]) - 1, int(round(gt * FPS)))
    return av["AV"].frame(av["spr"], av["mouth"][k], gt, float(av["lev"][k]))

def compose(fmt, base, vis, p, t, gt, acc, ci, av):
    sc = p["sc"]
    if fmt in ("story", "pip"):
        fr = draw_visual(base.copy(), vis, t, p["dur"], acc); d = ImageDraw.Draw(fr)
        if sc.get("card"): draw_card(d, sc["card"], t, acc)
        if ci >= 0: draw_sub(d, p["ch"][ci], (t - p["times"][ci]) / .15, acc)
        if fmt == "pip":
            im, dy, dx = _avatar_img(av, gt); R = 360; cx, cy = 230, H - 400
            bub = Image.new("RGBA", (R, R), acc + (255,))
            bub.alpha_composite(Image.new("RGBA", (R, R), (20, 20, 26, 200)))
            bub.alpha_composite(im, ((R - im.width) // 2 + dx, 4 + dy))
            ring = Image.new("RGBA", (R + 24, R + 24), (0, 0, 0, 0)); rd = ImageDraw.Draw(ring)
            rd.ellipse((0, 0, R + 23, R + 23), fill=acc + (255,))
            ring.paste(bub, (12, 12), av["mask"])
            fr.alpha_composite(ring, (cx - R // 2 - 12, cy - R // 2 - 12))
        return fr
    if fmt == "presenter":
        shot, side = p.get("shot", "medium"), p.get("side", 0)
        lay = draw_visual(Image.new("RGBA", (W, H), (0, 0, 0, 0)), vis, t, p["dur"], acc)
        sc_ = {"wide": .62, "medium": .58, "close": .6}[shot]
        small = lay.resize((int(W * sc_), int(H * sc_)), Image.BILINEAR)
        vx = W / 2 - side * 170          # en plano general el visual se aparta al lado contrario de Pablo
        vy = H * (.44 if shot == "wide" else .39)
        fr = base.copy(); fr.alpha_composite(small, (int(vx - small.width / 2), int(vy - H * .56 * sc_)))
        b = av["body"][shot]
        if shot == "wide":
            # entra andando desde donde estaba hasta su sitio (0,8 s), con paso y pequeño rebote
            fx, tx = p["from_x"], p["to_x"]
            w = min(1.0, t / .8); x = fx + (tx - fx) * (1 - (1 - w) ** 2)
            walking = w < 1.0 and abs(tx - fx) > 20
            stride = (1 if int(t / .14) % 2 else -1) if walking else 0
            im = b.frame(gt, stride); top = H - im.height - 20 - (abs(math.sin(t * 22)) * 10 if walking else 0)
        else:
            x = W * (.4 if shot == "medium" else .42); im = b.frame(gt); top = 960 if shot == "medium" else 1120
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        gd.ellipse((x - 470, H - 880, x + 470, H + 200), fill=acc + (70,))
        fr.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
        fr.alpha_composite(im, (int(x - (AVX + 500) * b.k), int(top)))
        d = ImageDraw.Draw(fr)
        if sc.get("card"): draw_card(d, sc["card"], t, acc, y0=H - 560, left=(shot == "wide" and side > 0))
        if ci >= 0: draw_sub(d, p["ch"][ci], (t - p["times"][ci]) / .15, acc)
        return fr
    # captions
    fr = draw_visual(base.copy(), vis, t, p["dur"], acc)
    fr.alpha_composite(Image.new("RGBA", (W, H), (8, 8, 10, 165)))
    b = av["body"]["medium"]; im = b.frame(gt)
    fr.alpha_composite(im, (int(W / 2 - (AVX + 500) * b.k), 1180))
    if ci >= 0:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        CAP.draw_chunk(lay, p["ch"][ci], (t - p["times"][ci]) / .2, acc, cy=.36)
        fr.alpha_composite(lay)
    return fr

def render(spec, outp):
    CAP.VOICE = spec.get("voice")
    if "qrise" in spec: os.environ["TTS_QRISE"] = str(spec["qrise"])
    seed = int(spec.get("seed", 0)); scenes = spec["scenes"]
    acc = ACC.get(spec.get("accent"), list(ACC.values())[seed % 5])
    tmpd = tempfile.mkdtemp()
    cov = spec.get("cover"); CD = 0.3 if cov else 0.0
    plan = continuous_plan(scenes, tmpd, CD)   # one natural narration for the whole video
    t0, step = (plan[-1]["start"] + plan[-1]["dur"], 0) if plan else (CD, 0)
    for i, sc in enumerate(scenes if not plan else []):
        say_raw = sc["say"]; hl = {CAP.norm(w) for g in re.findall(r"\*([^*]+)\*", say_raw) for w in g.split() if CAP.norm(w)}
        say = say_raw.replace("*", "")
        wav = os.path.join(tmpd, f"n{i}.wav"); ad = CAP.tts(say, wav)
        if ad and CAP.LAST_WORDS:
            ch, times = CAP.timed_subtitles(say, CAP.LAST_WORDS, hl)
        else:
            toks = say.split(); ch = [[(w, CAP.norm(w) in hl, WHITE) for w in toks[j:j + 3]] for j in range(0, len(toks), 3)]
            sp = ad or max(2.0, len(toks) / 2.6); times = [j * sp / max(1, len(ch)) for j in range(len(ch))]
        dur = (ad or max(2.0, len(say.split()) / 2.6)) + 0.55
        if sc.get("step"): step += 1
        plan.append(dict(sc=sc, ch=ch, times=times, start=t0, dur=dur, wav=wav if ad else None, step=step))
        t0 += dur
    total = t0; base = background(acc, seed)
    global OUTFIT_I
    OUTFIT_I = outfit_index(spec, outp)
    fmt = spec.get("format", "story")
    if fmt not in FORMATS: fmt = "story"
    av = setup_avatar(fmt, plan, total)
    files = []
    if cov:
        import cover
        cimg = cover.render(cov, acc, seed, None)
        cpng = os.path.join(tmpd, "cover.png"); cimg.save(cpng); cimg.save(os.path.splitext(outp)[0] + ".jpg", quality=90)
        cout = os.path.join(tmpd, "cover.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", cpng, "-vf",
                        f"format=yuv420p,loop=-1:1,trim=duration={CD}", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS), cout], check=True)
        files.append(cout)
    cnt = spec.get("counter")
    for i, p in enumerate(plan):
        n = int(round(p["dur"] * FPS)); out = os.path.join(tmpd, f"s{i}.mp4")
        pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                               "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
        for kf in range(n):
            t = kf / FPS; gt = p["start"] + t
            vis = p["sc"].get("visual", {"type": "hero", "icon": "globe"})
            ci = max([j for j, tt in enumerate(p["times"]) if tt <= t], default=-1)
            fr = compose(fmt, base, vis, p, t, gt, acc, ci, av); d = ImageDraw.Draw(fr)
            if cnt:
                txt = f"✓ {p['step']}/{cnt['total']}"; f = F("Black", 40); tw = d.textlength(txt, font=f)
                d.rounded_rectangle((60, 120, 60 + tw + 50, 190), 16, fill=(245, 242, 235))
                d.text((85, 155), txt, font=f, fill=(20, 120, 60), anchor="lm")
            d.text((W - 60, H - 150), M.BRAND["handle"], font=F("SemiBold", 30), fill=(150, 150, 160), anchor="rm")
            d.rectangle((0, H - 10, W, H), fill=(25, 25, 30)); d.rectangle((0, H - 10, int(W * gt / total), H), fill=acc)
            im = fr.convert("RGB")
            if t < .18:   # punch-in on cut
                z = 1 + .05 * (1 - ease(t / .18)); zw, zh = int(W / z), int(H / z)
                im = im.crop(((W - zw) // 2, (H - zh) // 2, (W - zw) // 2 + zw, (H - zh) // 2 + zh)).resize((W, H), Image.BILINEAR)
            pr.stdin.write(im.tobytes())
        pr.stdin.close()
        if pr.wait() != 0: raise SystemExit("ffmpeg failed")
        files.append(out)
    lst = os.path.join(tmpd, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    music = os.path.join(tmpd, "m.wav"); M.music(music, total, [p["start"] for p in plan], seed)
    if any(p["wav"] for p in plan):
        parts = []
        for p in plan: parts += ["-i", p["wav"]] if p["wav"] else ["-f", "lavfi", "-t", "0.1", "-i", "anullsrc=r=22050:cl=mono"]
        flt = "".join(f"[{k + 1}:a]adelay={int(p['start'] * 1000)}|{int(p['start'] * 1000)},aresample=44100,aformat=channel_layouts=stereo[a{k}];" for k, p in enumerate(plan))
        flt += "".join(f"[a{k}]" for k in range(len(plan))) + f"amix=inputs={len(plan)}:normalize=0,volume=1.6[voice];"
        flt += "[0:a]volume=0.30[mus];[voice][mus]amix=inputs=2:normalize=0,alimiter=limit=0.95[out]"
        mix = os.path.join(tmpd, "mix.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", music] + parts + ["-filter_complex", flt, "-map", "[out]", "-t", f"{total:.3f}", mix], check=True)
        music = mix
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", music, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", outp + ".part.mp4"], check=True)
    os.rename(outp + ".part.mp4", outp)
    print(f"OK {outp} {total:.1f}s story")
