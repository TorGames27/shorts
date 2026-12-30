"""Voz de Álvaro para el TikTok de El Bar de Tor (rama aparte)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import captions as C
os.environ["TTS_ENGINE"] = "edge"
L = ["¿Otra noche jugando solo?",
     "Pásate por El Bar de Tor, el Díscord de Tor Guéims.",
     "Pilla mesa y monta equipo: Válorant, Máincraft, Fórnait, y más.",
     "En la carta: mesas de voz, sorteos, rangos y los clips de los directos.",
     "Te guardamos sitio. Tienes el enlace en pantalla."]
os.makedirs("barvoz", exist_ok=True); info = {}
for tag, rate in (("a", "-6%"), ("b", "+6%")):
    os.environ["TTS_RATE"] = rate
    for i, t in enumerate(L):
        n = f"{tag}{i}"; d = C.tts(t, f"/tmp/{n}.wav"); assert d, n
        os.system(f"ffmpeg -y -loglevel error -i /tmp/{n}.wav barvoz/{n}.flac"); info[n] = [d, C.LAST_WORDS]
json.dump(info, open("barvoz/info.json", "w"), ensure_ascii=False)
