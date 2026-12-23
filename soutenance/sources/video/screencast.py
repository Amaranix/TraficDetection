"""Capture d'écran haute qualité d'une page Playwright : images CDP (JPEG) envoyées à ffmpeg à 30 i/s constants."""
import base64
import ctypes
import subprocess
import threading
import time
from pathlib import Path

FF = Path(r"C:\Users\user\AppData\Local\Temp\claude\s\737634109411\scratchpad\ffpath").read_text().strip()
FPS = 30


class Recorder:
    def __init__(self, page, out: str, size=(1920, 1080)):
        self.page, self.out, self.size = page, out, size
        self.cdp = page.context.new_cdp_session(page)
        self.last = None          # dernière image JPEG reçue
        self.lock = threading.Lock()
        self.running = False
        self.events = []          # (t, type) pour les bruitages
        self.n = 0
        self.t0 = None

    def _on_frame(self, params):
        with self.lock:
            self.last = base64.b64decode(params["data"])
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
        except Exception:
            pass

    def _writer(self):
        n = 0
        self.n = 0
        while self.running:
            target = self.t0 + n / FPS
            delay = target - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            elif delay < -0.5:  # retard (machine chargée, veille) : on saute au lieu de rattraper en rafale
                self.t0 = time.monotonic() - n / FPS
            with self.lock:
                frame = self.last
            if frame is not None:
                try:
                    self.proc.stdin.write(frame)
                except (BrokenPipeError, OSError):
                    break
                n += 1
                self.n = n
            else:
                time.sleep(0.005)
                self.t0 = time.monotonic()  # tant qu'aucune image n'est arrivée, l'horloge ne démarre pas
        self.frames = n

    def start(self):
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)  # pas de veille pendant le tournage
        w, h = self.size
        self.proc = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                                      "-vf", f"scale={w}:{h}:flags=lanczos:in_range=pc:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                                      "-pix_fmt", "yuv420p", self.out], stdin=subprocess.PIPE)
        self.cdp.on("Page.screencastFrame", self._on_frame)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": w, "maxHeight": h, "everyNthFrame": 1})
        self.t0 = time.monotonic()
        self.running = True
        self.thread = threading.Thread(target=self._writer, daemon=True)
        self.thread.start()

    def mark(self, kind):
        # temps vidéo (images écrites), pour que les bruitages restent calés même après un retard
        self.events.append((round(self.n / FPS, 3), kind))

    def stop(self):
        self.running = False
        self.thread.join()
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        self.proc.stdin.close()
        self.proc.wait()
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        return self.frames / FPS
