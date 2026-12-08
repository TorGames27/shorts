"""Royalty-free background images from Pixabay (Content License: commercial use, no attribution required;
we still show a small "Imágenes: Pixabay" credit as the API asks). Needs env PIXABAY_API_KEY.
Images are downloaded (no hotlinking) and cached for 24 h in .cache/pixabay/."""
import hashlib, json, os, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".cache", "pixabay")
UA = {"User-Agent": "shorts-bot/1.0"}

def _get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()

def search(query, seed=0):
    """Return a local path to a portrait-friendly photo for `query`, or None."""
    key = os.environ.get("PIXABAY_API_KEY")
    if not key or not query: return None
    os.makedirs(CACHE, exist_ok=True)
    h = hashlib.sha1(query.lower().encode()).hexdigest()[:16]
    meta = os.path.join(CACHE, h + ".json")
    try:
        if os.path.exists(meta) and time.time() - os.path.getmtime(meta) < 86400:
            hits = json.load(open(meta))
        else:
            hits = []
            for orient in ("vertical", "all"):
                q = urllib.parse.urlencode({"key": key, "q": query[:100], "image_type": "photo", "orientation": orient,
                                            "safesearch": "true", "per_page": 20, "min_width": 1000})
                hits = json.loads(_get("https://pixabay.com/api/?" + q)).get("hits", [])
                if hits: break
            people = {"woman", "man", "girl", "boy", "people", "person", "portrait", "face", "model", "child", "lady", "couple", "fashion"}
            ok = [x for x in hits if not people & {t.strip() for t in x.get("tags", "").lower().split(",")}]
            hits = [{"id": x["id"], "url": x.get("largeImageURL") or x.get("webformatURL")} for x in (ok or hits)]
            json.dump(hits, open(meta, "w"))
        if not hits: return None
        pick = hits[seed % min(len(hits), 8)]
        path = os.path.join(CACHE, f"{pick['id']}.jpg")
        if not os.path.exists(path):
            open(path, "wb").write(_get(pick["url"], 40))
        return path
    except Exception as e:
        print("Pixabay error:", e); return None

def background(path, size, tint):
    """Cover-crop to `size`, darken and tint with the theme colour so subtitles stay readable."""
    W, H = size
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x0, y0 = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x0, y0, x0 + W, y0 + H))
    im = ImageEnhance.Color(im).enhance(0.85)
    im = ImageEnhance.Brightness(im).enhance(0.55)
    over = Image.new("RGB", size, tint)
    im = Image.blend(im, over, 0.22)
    # vertical vignette: darker at top/bottom and behind the subtitle band
    g = np.linspace(0, 1, H)[:, None]
    shade = 0.55 + 0.45 * (1 - (np.abs(g - 0.5) * 2) ** 2)
    arr = (np.asarray(im).astype(np.float32) * shade[..., None]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr)
