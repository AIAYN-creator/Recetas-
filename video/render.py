#!/usr/bin/env python3
"""Convierte teaser.html en vídeo, fotograma a fotograma.

    python video/render.py            # assets/teaser.mp4, con el sonido de sonido.py
    python video/render.py --corto    # assets/teaser.webp, muda y en bucle

Necesita ffmpeg y `pip install playwright numpy pillow scipy` (y, la primera vez,
`playwright install chromium`).

Una captura es un instante congelado; una cámara de verdad deja el obturador abierto. Por
eso los fotogramas con movimiento son la media de varias capturas muy seguidas: es lo que
hace que lo rápido se vea fluido y no a saltos.
"""
import argparse
import functools
import http.server
import io
import math
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
FPS = 30
OBTURADOR = .5 / FPS      # abierto la mitad de lo que dura el fotograma
# Las capturas se suman en luz lineal, no en los valores con gamma de la pantalla.
# Con tablas ya calculadas: elevar a 2,2 seis millones de números por captura es lento
A_LUZ = ((np.arange(256) / 255) ** 2.2 * 65535).astype(np.uint32)
A_PANTALLA = np.rint((np.arange(65536) / 65535) ** (1 / 2.2) * 255).astype(np.uint8)


class Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def abrir(p, url: str):
    pagina = p.chromium.launch().new_page(viewport={"width": 1920, "height": 1080})
    pagina.goto(url)
    pagina.evaluate("window.__ready")
    return pagina


def fotografiar(url: str, numeros: list[int], carpeta: str) -> None:
    with sync_playwright() as p:
        pagina = abrir(p, url)

        def captura(t: float) -> bytes:
            pagina.evaluate("t => window.__seek(t)", t)
            return pagina.screenshot()

        for n in numeros:
            t0, t1 = max(0, n / FPS - OBTURADOR / 2), n / FPS + OBTURADOR / 2
            primera, ultima = captura(t0), captura(t1)
            destino = Path(carpeta, f"{n:05}.png")
            if primera == ultima:                       # nada se mueve: vale una
                destino.write_bytes(primera)
                continue
            pixeles = pagina.evaluate("([a, b]) => window.__motion(a, b)", [t0, t1])
            cuantas = min(12, max(4, math.ceil(pixeles / 24) + 1))
            medias = [captura(t0 + (t1 - t0) * i / (cuantas - 1)) for i in range(1, cuantas - 1)]
            luz = sum(A_LUZ[np.asarray(Image.open(io.BytesIO(c)).convert("RGB"))]
                      for c in [primera, *medias, ultima]) // cuantas
            Image.fromarray(A_PANTALLA[luz]).save(destino, compress_level=1)


def main() -> None:
    ap = argparse.ArgumentParser(description="Convierte teaser.html en vídeo")
    ap.add_argument("--corto", action="store_true", help="la versión muda del README")
    ap.add_argument("--salida", type=Path, help="dónde guardarlo (por defecto, en assets/)")
    ap.add_argument("--procesos", type=int, default=max(1, min(8, (os.cpu_count() or 3) - 2)))
    a = ap.parse_args()
    salida = a.salida or RAIZ / "assets" / ("teaser.webp" if a.corto else "teaser.mp4")

    servidor = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Servidor, directory=RAIZ))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{servidor.server_port}/video/teaser.html" + ("?corto" if a.corto else "")

    with sync_playwright() as p:
        total = round(abrir(p, url).evaluate("window.__dur") * FPS)
    with tempfile.TemporaryDirectory() as carpeta:
        print(f"{total} fotogramas con {a.procesos} navegadores…", flush=True)
        with ProcessPoolExecutor(a.procesos) as grupo:
            tareas = [grupo.submit(fotografiar, url, list(range(i, total, a.procesos)), carpeta)
                      for i in range(a.procesos)]
            for tarea in tareas:
                tarea.result()
        entrada = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{carpeta}/%05d.png"]
        if a.corto:
            orden = [*entrada, "-vf", "fps=20,scale=1200:-1:flags=lanczos", "-c:v", "libwebp_anim",
                     "-q:v", "68", "-compression_level", "4", "-loop", "0", str(salida)]
        else:
            sonido = Path(carpeta, "sonido.wav")
            subprocess.run([sys.executable, str(RAIZ / "video/sonido.py"), str(sonido)], check=True)
            orden = [*entrada, "-i", str(sonido), "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p",
                     "-af", "loudnorm=I=-16:TP=-4:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "160k",
                     "-movflags", "+faststart", str(salida)]
        subprocess.run(orden, check=True)
    print(f"{salida} · {salida.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
