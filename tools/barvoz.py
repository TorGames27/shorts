"""Voz de Álvaro para el TikTok de El Bar de Tor (rama aparte)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import captions as C
os.environ["TTS_ENGINE"] = "edge"; os.environ["TTS_RATE"] = "+6%"
L = ["Otra noche jugando solo. Tu equipo eres tú, y encima vas perdiendo.",
 "Pues hay un bar donde te guardan sitio. Se llama El Bar de Tor, y es el Díscord de Tor Guéims.",
 "Funciona así. Entras, aceptas las normas, y ya eres cliente de la casa.",
 "Eliges tus juegos, te sientas en una mesa de voz y montas equipo. Válorant, Máincraft, Fórnait, lo que te eches.",
 "Cuanto más hablas, más subes. Empiezas de cliente y acabas de leyenda del bar.",
 "Y nada más entrar tienes quinientas monedas. Ahorra, y te compras un saludo en directo, o eliges a qué juega Tor. Aunque no le haga gracia.",
 "También hay sorteos, karaoke para los valientes, y los mejores clips de los directos.",
 "Así que deja de hablar con la pared. Te guardamos sitio en El Bar de Tor."]
os.makedirs("barvoz", exist_ok=True); info = []
for i, t in enumerate(L):
    d = C.tts(t, f"/tmp/z{i}.wav"); assert d, i
    os.system(f"ffmpeg -y -loglevel error -i /tmp/z{i}.wav barvoz/z{i}.flac"); info.append([t, d, C.LAST_WORDS])
json.dump(info, open("barvoz/info3.json", "w"), ensure_ascii=False)
# intento 2
