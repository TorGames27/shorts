"""Muestras de entonación: cada pregunta, tal cual (antes) y con la subida de tono final (después)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import captions as C
os.environ["TTS_ENGINE"] = "edge"; os.environ.setdefault("TTS_RATE", "-6%")
QS = ["¿Tú sabías que tus audios viajan por el fondo del mar?",
      "¿Cambiarías de operadora por tener fibra más rápida?",
      "¿Y tú qué opinas, te fías de la IA?",
      "Pues esto ya está pasando. ¿Te habías dado cuenta?"]
out = sys.argv[1] if len(sys.argv) > 1 else "samples"
parts = []
for i, q in enumerate(QS):
    for tag, amt in (("antes", "0"), ("despues", "0.45")):
        os.environ["TTS_QRISE"] = amt; w = f"/tmp/q{i}_{tag}.wav"; C.tts(q, w); parts.append(w)
        parts.append("silence")
lst = []
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", "0.7", "-i", "anullsrc=r=44100:cl=mono", "/tmp/sil.wav"], check=True)
open("/tmp/l.txt", "w").write("".join(f"file '{p if p != 'silence' else '/tmp/sil.wav'}'\n" for p in parts))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "/tmp/l.txt", "-b:a", "128k",
                os.path.join(out, "preguntas-antes-despues.mp3")], check=True)
print("ok")
