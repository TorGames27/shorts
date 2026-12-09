"""Imagen para tuits (1600x900, 16:9).  python3 tools/make_card.py cards/specs/X.json cards/X.jpg
Spec: {"kicker": "5G · ESPAÑA", "title": "Titular corto con *palabra* resaltada", "big": "+20%" (opcional),
       "image": "cell tower antenna" (palabras en inglés para Pixabay, sin personas), "seed": 3}
Sin PIXABAY_API_KEY (o si falla) usa un fondo de colores de la marca."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter
import make_short as M
import images

W, H = 1600, 900
ACC = ["cyan", "magenta", "orange", "violet"]

def cover(im, size):
    s = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x, y, x + size[0], y + size[1]))

def wrap(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        t = " ".join(x for x, _ in cur + [(w[0], 0)])
        if cur and d.textlength(t, font=f) > maxw: lines.append(cur); cur = []
        cur.append(w)
    if cur: lines.append(cur)
    return lines

def main(specp, outp):
    sp = json.load(open(specp)); seed = int(sp.get("seed", 0))
    th = M.THEMES[seed % len(M.THEMES)] if isinstance(M.THEMES, list) else list(M.THEMES.values())[seed % len(M.THEMES)]
    M.apply_theme(th)
    acc = M.C[ACC[seed % 4]]
    img = images.search(sp.get("image"), seed) if sp.get("image") else None
    bg = images.background(img, (W, H), acc) if img else cover(M.make_bg(seed * 7 + 1), (W, H))
    fr = bg.convert("RGBA")
    # dark panel on the left for legibility
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for x in range(W):
        a = int(200 * max(0.0, 1 - x / (W * 0.85)) ** 1.2)
        sd.line((x, 0, x, H), fill=M.NIGHT + (a,))
    fr = Image.alpha_composite(fr, sh)
    d = ImageDraw.Draw(fr)
    # kicker pill
    k = sp.get("kicker", "TELECO · HOY").upper(); fk = M.font("Black", 36)
    tw = d.textlength(k, font=fk)
    d.rounded_rectangle((80, 80, 80 + tw + 56, 146), 33, fill=acc)
    d.text((80 + 28, 113), k, font=fk, fill=M.NIGHT, anchor="lm")
    y = 200
    if sp.get("big"):
        fb = M.font("Black", 190)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.text((76, y), sp["big"], font=fb, fill=acc, anchor="lt", stroke_width=6, stroke_fill=M.NIGHT)
        fr = Image.alpha_composite(Image.alpha_composite(fr, lay.filter(ImageFilter.GaussianBlur(16))), lay)
        d = ImageDraw.Draw(fr); y += 230
    # title with *highlights*
    words = []
    for part in re.split(r"(\*[^*]+\*)", sp["title"]):
        hl = part.startswith("*")
        for w in part.strip("*").split():
            if words and not hl and re.fullmatch(r"[:;,.!?)»]+", w): words[-1] = (words[-1][0] + w, words[-1][1])
            elif words and not hl and re.match(r"[:;,.!?)»]", w) and words[-1][1]: words[-1] = (words[-1][0] + w[0], True); words.append((w[1:], False)) if w[1:] else None
            else: words.append((w, hl))
    size = 78 if sp.get("big") else 96
    while True:
        ft = M.font("Black", size); lines = wrap(d, words, ft, 1080)
        if y + len(lines) * size * 1.12 < H - 150 or size <= 48: break
        size -= 6
    for ln in lines:
        x = 80
        for w, hl in ln:
            d.text((x, y), w, font=ft, fill=acc if hl else M.C["white"], stroke_width=3, stroke_fill=M.NIGHT)
            x += d.textlength(w + " ", font=ft)
        y += int(size * 1.12)
    # footer
    d.rectangle((80, H - 112, 200, H - 106), fill=acc)
    d.text((80, H - 70), M.BRAND["name"] + "  ·  " + M.BRAND["handle"], font=M.font("SemiBold", 32), fill=M.C["grey"], anchor="lm")
    if img: d.text((W - 30, H - 26), "Imagen: Pixabay", font=M.font("SemiBold", 22), fill=(200, 200, 215), anchor="rm")
    os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
    fr.convert("RGB").save(outp + ".part.jpg", quality=90); os.replace(outp + ".part.jpg", outp)
    print("OK", outp, "photo" if img else "no-photo")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
