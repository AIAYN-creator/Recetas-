#!/usr/bin/env python3
"""Graba guion.txt con Piper, una voz que funciona sin conexión.

    pip install piper-tts
    python video/voz.py es_ES-davefx-medium.onnx tomas/

La voz (y su .onnx.json) está en huggingface.co/rhasspy/piper-voices y es de dominio
público (CC0). Cada toma sale un poco distinta: graba varias de cada frase, escúchalas y
copia la mejor a voz/1.wav, voz/2.wav... Si cambia lo que dura una frase, hay que ajustar
los tiempos en teaser.html y en sonido.py.
"""
import sys
import wave
from pathlib import Path

from piper import PiperVoice, SynthesisConfig

TOMAS = [.2, .35, .35, .5, .5, .6]      # cuánto varía cada una: más es más expresiva y menos clara


def main(modelo: str, carpeta: str) -> None:
    voz = PiperVoice.load(modelo)
    destino = Path(carpeta)
    destino.mkdir(parents=True, exist_ok=True)
    frases = Path(__file__).with_name("guion.txt").read_text(encoding="utf-8").splitlines()
    for i, frase in enumerate(filter(None, frases), 1):
        for k, variacion in enumerate(TOMAS, 1):
            with wave.open(str(destino / f"{i}-toma{k}.wav"), "wb") as archivo:
                voz.synthesize_wav(frase, archivo, syn_config=SynthesisConfig(
                    length_scale=1.04, noise_scale=variacion, noise_w_scale=.333))
        print(frase)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
