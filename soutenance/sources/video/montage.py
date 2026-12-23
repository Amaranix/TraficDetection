"""Montage final : retire les temps morts (repères cut_in/cut_out), recale les bruitages, génère le son, assemble le MP4."""
import json
import shutil
import subprocess
from pathlib import Path

SCR = Path(__file__).parent
FF = (SCR / "ffpath").read_text().strip()
PY = r"C:\Users\user\Desktop\Omniroute\Projet-Track_Vehicule\.venv\Scripts\python.exe"
OUT = Path(r"C:\Users\user\Desktop\Soutenance_Vigie\4_Video_Demo_Vigie.mp4")

raw = SCR / "film_events_raw.json"
if not raw.exists():
    shutil.copy(SCR / "film_events.json", raw)
ev = json.loads(raw.read_text(encoding="utf-8"))
ins = [t for t, k in ev["events"] if k == "cut_in"]
outs = [t for t, k in ev["events"] if k == "cut_out"]
cuts = list(zip(ins, outs))
assert all(a < b for a, b in cuts), cuts


def shift(t):
    return t - sum(min(b, t) - a for a, b in cuts if t > a)


events = [(round(shift(t), 3), k) for t, k in ev["events"]
          if k not in ("cut_in", "cut_out") and not any(a < t < b for a, b in cuts)]
duration = shift(ev["duration"])
(SCR / "film_events.json").write_text(json.dumps({"duration": duration, "events": events}), encoding="utf-8")
print("coupes", cuts, "durée finale", round(duration, 1))

cond = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in cuts) or "0"
subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(SCR / "film.mp4"),
                "-vf", f"select='not({cond})',setpts=N/30/TB", "-r", "30",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", str(SCR / "film_cut.mp4")], check=True)
subprocess.run([PY, str(SCR / "sound.py")], check=True)
subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(SCR / "film_cut.mp4"), "-i", str(SCR / "film_audio.wav"),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(OUT)], check=True)
print("vidéo :", OUT)
