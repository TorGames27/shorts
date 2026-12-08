"""Portada vertical (1080x1920) para Shorts/TikTok: foto de fondo, etiqueta, cifra enorme y titular corto.
Spec: "cover": {"kicker": "OPERADORAS", "title": "Tu factura *sube* en enero", "big": "+3,2%", "image": "smartphone bill"}"""
import re
from PIL import Image, ImageDraw, ImageFilter
import make_short as M
import images

W, H = 1080, 1920

def _words(title):
    out = []
    for part in re.split(r"(\*[^*]+\*)", title):
        hl = part.startswith("*")
        for w in part.strip("*").split():
            if out and re.fullmatch(r"[:;,.!?)»]+", w): out[-1] = (out[-1][0] + w, out[-1][1])
            else: out.append((w, hl))
    return out

def _wrap(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        t = " ".join(x for x, _ in cur + [w])
        if cur and d.textlength(t, font=f) > maxw: lines.append(cur); cur = []
        cur.append(w)
    if cur: lines.append(cur)
    return lines

def render(cov, accent, seed=0, fallback_image=None):
    q = cov.get("image") or fallback_image
    img = images.search(q, seed + 99) if q else None
    if img:
        bg = images.background(img, (W, H), accent)
    else:
        bg = M.make_bg(seed * 13 + 5); x = (bg.width - W) // 2; y = (bg.height - H) // 2
        bg = bg.crop((x, y, x + W, y + H))
    fr = bg.convert("RGBA")
    sh = Image.new("RGBA", (W, H), M.NIGHT + (110,)); fr = Image.alpha_composite(fr, sh)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    # kicker
    k = cov.get("kicker", "TELECO · HOY").upper(); fk = M.font("Black", 54)
    tw = d.textlength(k, font=fk)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 300, W / 2 + tw / 2 + 40, 400), 50, fill=accent)
    d.text((W / 2, 350), k, font=fk, fill=M.NIGHT, anchor="mm")
    y = 560
    if cov.get("big"):
        size = 330
        while size > 150 and d.textlength(cov["big"], font=M.font("Black", size)) > W - 100: size -= 20
        d.text((W / 2, y + size / 2), cov["big"], font=M.font("Black", size), fill=accent, anchor="mm",
               stroke_width=12, stroke_fill=M.NIGHT)
        y += size + 60
    words = _words(cov.get("title", ""))
    size = 130
    while True:
        f = M.font("Black", size); lines = _wrap(d, words, f, W - 120)
        if len(lines) <= 4 or size <= 70: break
        size -= 10
    for ln in lines:
        tw = d.textlength(" ".join(w for w, _ in ln), font=f); x = W / 2 - tw / 2
        for w, hl in ln:
            d.text((x, y), w, font=f, fill=accent if hl else M.C["white"], stroke_width=8, stroke_fill=M.NIGHT)
            x += d.textlength(w + " ", font=f)
        y += int(size * 1.12)
    fr = Image.alpha_composite(Image.alpha_composite(fr, lay.filter(ImageFilter.GaussianBlur(20))), lay)
    d = ImageDraw.Draw(fr)
    d.text((W / 2, H - 260), M.HANDLE, font=M.font("SemiBold", 40), fill=M.C["grey"], anchor="mm")
    if img: d.text((W - 36, H - 44), "Imágenes: Pixabay", font=M.font("SemiBold", 24), fill=(200, 200, 215), anchor="rm")
    return fr.convert("RGB")
