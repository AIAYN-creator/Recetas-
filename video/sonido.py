#!/usr/bin/env python3
"""La banda sonora del vídeo: música, efectos y voz, con los tiempos de teaser.html.

    python video/sonido.py salida.wav

Todo está sintetizado aquí, salvo la voz (voz/*.wav, que genera voz.py). No hay ninguna
grabación ni música de nadie. Necesita numpy y scipy.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

AQUI = Path(__file__).resolve().parent
HZ = 48000
azar = np.random.default_rng(11)

# --- los mismos tiempos que la versión narrada de teaser.html ---
DUR, MARCA, VUELO, IZQ, DER, FIN = 25.6, 2.75, 3.75, 7.7, 9.4, 20.9
PASOS = [11.6, 12.75, 14.05, 15.15, 16]
MAS = [18.45, 18.9]
VOZ = [.35, 3.15, 5.3, 12.2, 16.9, 21.45]      # cuándo entra cada frase del guion
LOGO = 21.6                                    # el último acorde cae con el logo


def tiempo(dur: float) -> np.ndarray:
    return np.arange(int(HZ * dur)) / HZ


def filtrar(x, tipo: str, corte, orden: int = 2):
    return sosfilt(butter(orden, corte, tipo, fs=HZ, output="sos"), x)


def nota(midi: int) -> float:
    return 440 * 2 ** ((midi - 69) / 12)


def nivel(x) -> float:
    return float(np.sqrt(np.mean(np.square(x))))


# ── instrumentos ───────────────────────────────────────────────────
def cuerda(midi: int, dur: float = 1.5, fuerza: float = 1.0):
    """Guitarra de Karplus-Strong: un golpe de ruido que da vueltas por una cuerda y se
    apaga un poco en cada una. El retardo no es entero, así que se reparte entre dos
    muestras para que afine."""
    vuelta = HZ / nota(midi) - .5
    entero, resto = int(vuelta), vuelta % 1
    golpe = np.zeros(int(HZ * dur))
    golpe[:entero] = filtrar(azar.uniform(-1, 1, entero), "low", 2600 + 3000 * fuerza)
    apagado = .9965 if midi > 55 else .9975
    lazo = np.zeros(entero + 3)
    lazo[0] = 1
    lazo[entero:] = -apagado * np.convolve([1 - resto, resto], [.5, .5])
    y = lfilter([1], lazo, golpe)
    y -= y.mean()
    t = tiempo(dur)[:len(y)]
    y *= np.minimum(1, t / .00125) * np.minimum(1, (dur - t) / .08)
    return y / np.abs(y).max() * fuerza


def bajo(midi: int, dur: float):
    t, w = tiempo(dur), 2 * np.pi * nota(midi)
    y = np.sin(w * t) + .35 * np.sin(2 * w * t) * np.exp(-3 * t)
    return y * np.exp(-1.6 * t) * np.minimum(1, t / .012) * np.minimum(1, (dur - t) / .06)


def roce(fuerza: float):
    t = tiempo(.09)
    return filtrar(azar.standard_normal(len(t)), "high", 5200) * np.exp(-55 * t) * fuerza


def aire(dur: float, desde: float, hasta: float, cima: float = .4):
    """Algo que pasa volando: ruido por un filtro cuyo centro se desliza de un tono a otro."""
    t = tiempo(dur)
    ruido, y, trozos = azar.standard_normal(len(t)), np.zeros(len(t)), 16
    donde = t / dur * (trozos - 1)
    for i in range(trozos):                      # filtros fijos, fundidos uno con el siguiente
        centro = desde * (hasta / desde) ** (i / (trozos - 1))
        y += filtrar(ruido, "band", [centro / 1.5, min(centro * 1.5, 20000)]) * np.clip(1 - np.abs(donde - i), 0, 1)
    u = t / dur
    y *= np.where(u < cima, np.sin(np.pi / 2 * u / cima), np.cos(np.pi / 2 * (u - cima) / (1 - cima))) ** 2
    return y / np.abs(y).max()


def madera(tono: float, dur: float = .08):
    t = tiempo(dur)
    cuerpo = np.sin(2 * np.pi * tono * t) * np.exp(-60 * t)
    chasquido = filtrar(azar.standard_normal(len(t)), "band", [2300, 4400]) * np.exp(-380 * t)
    return .9 * cuerpo + .6 * chasquido


def burbuja(tono: float, dur: float = .2):
    t = tiempo(dur)
    sube = tono * (1.9 - .9 * np.exp(-30 * t))
    return np.sin(2 * np.pi * np.cumsum(sube) / HZ) * np.exp(-26 * t)


def golpe_sordo(tono: float, dur: float = .8):
    t = tiempo(dur)
    baja = tono * (1 + 2.2 * np.exp(-28 * t))
    return np.tanh(1.8 * np.sin(2 * np.pi * np.cumsum(baja) / HZ) * np.exp(-5.5 * t))


# ── mesa de mezclas ────────────────────────────────────────────────
class Pista:
    """Coloca sonidos en el tiempo y en el espacio, y les pone a todos la misma sala."""

    def __init__(self, eco: float):
        self.seco = np.zeros((int(HZ * (DUR + 4)), 2))
        self.sala = np.zeros_like(self.seco)
        self.eco = eco

    def poner(self, x, t, volumen, lado=0.0, eco=.25, hasta=None):
        lados = np.linspace(lado, lado if hasta is None else hasta, len(x))
        estereo = np.stack([np.sqrt((1 - lados) / 2), np.sqrt((1 + lados) / 2)], 1) * (x * volumen)[:, None]
        i = int(max(0, t) * HZ)
        self.seco[i:i + len(x)] += estereo
        self.sala[i:i + len(x)] += estereo * eco

    def mezclar(self):
        t = tiempo(self.eco * 1.3)
        cola = azar.standard_normal((len(t), 2)) * np.exp(-6.9 * t / self.eco)[:, None] * (t > .012)[:, None]
        cola = filtrar(cola.T, "low", 3600).T
        cola /= np.sqrt((cola ** 2).sum(0))
        mojado = np.stack([fftconvolve(self.sala[:, c], cola[:, c])[:len(self.seco)] for c in (0, 1)], 1)
        return (self.seco + mojado)[:int(HZ * DUR)]


# ── la música: 105 pulsos por minuto, en sol ───────────────────────
COMPAS = 60 / 105 * 4
ACORDES = {"Sol": (43, [55, 59, 62, 67, 71, 74]), "Mim": (40, [52, 59, 64, 67, 71, 76]),
           "Do": (48, [55, 60, 64, 67, 72, 76]), "Re": (50, [57, 62, 66, 69, 74, 78])}


def musica():
    p = Pista(eco=1.4)

    def compas(t0, acorde, fuerza, punteo=(0, 3, 2, 4, 1, 3, 5, 4), completo=True):
        raiz, notas = ACORDES[acorde]
        for k, i in enumerate(punteo):
            if i is not None:
                t = t0 + k * COMPAS / 8 + azar.uniform(-.006, .006)      # nadie toca clavado
                p.poner(cuerda(notas[i], 1.5, .75 + .25 * (k % 4 == 0)), t, fuerza * .3, (i - 2.5) * .1, .3)
        if completo:
            p.poner(bajo(raiz, COMPAS * .46), t0, fuerza * .15, eco=.05)
            p.poner(bajo(raiz + (0 if acorde == "Do" else 7), COMPAS * .3), t0 + COMPAS * .625, fuerza * .1, eco=.05)
            for k in range(8):
                p.poner(roce(1 if k % 2 else .55), t0 + k * COMPAS / 8, fuerza * .1, .25, .12)

    entra = LOGO - 7 * COMPAS
    compas(entra - 2 * COMPAS, "Mim", .55, (0, None, None, 3, None, None, 2, None), False)   # el tocho: casi nada
    compas(entra - COMPAS, "Re", .7, (0, None, 2, None, 3, 4, 5, None), False)               # se ordena: sube
    for i, (acorde, fuerza) in enumerate([("Sol", .9), ("Mim", .85), ("Do", .9), ("Re", 1),
                                          ("Sol", 1), ("Do", 1), ("Re", .95)]):
        compas(entra + i * COMPAS, acorde, fuerza)
    for k, midi in enumerate([43, 55, 59, 62, 67, 71, 79]):                                   # rasgueo final
        p.poner(cuerda(midi, 3.4), LOGO + k * .035, .34, (k - 3) * .09, .4)
    p.poner(bajo(43, 3), LOGO, .16, eco=.1)
    return filtrar(p.mezclar().T, "high", 45).T


# ── los efectos: papel, madera y poco más ──────────────────────────
def efectos():
    p = Pista(eco=1.1)
    for i in range(5):                                            # el rotulador
        p.poner(aire(.16, 1800, 4200, .3), MARCA + i * .09, .1, -.4 + .15 * i, .15)
    p.poner(aire(1.3, 260, 2600, .6), VUELO - .05, .42, .4, .45, hasta=-.4)
    for c in range(6):                                            # cada columna, al llegar
        p.poner(madera(170 + 14 * c, .12), VUELO + .95 + c * .125, .34, -.5 + .2 * c, .2)
    for i in range(5):
        p.poner(madera(300 + 18 * i), IZQ + i * .07, .13, -.5, .2)
        p.poner(madera(230 - 10 * i), DER + i * .13, .15, -.25 + .18 * i, .2)
    p.poner(aire(.5, 200, 900), PASOS[0] - .2, .22, eco=.3)
    for t in PASOS[1:]:                                           # clic en Siguiente
        p.poner(madera(210), t, .55, .4, .15)
        p.poner(madera(270, .06), t + .075, .32, .4, .15)
        p.poner(aire(.5, 300, 1700), t + .05, .2, .3, .3, hasta=-.2)
    p.poner(aire(.6, 1500, 350), PASOS[-1] + .8, .22, eco=.3)
    for t, tono in zip(MAS, (444, 593)):                          # clic en el +
        p.poner(madera(230), t, .5, -.2, .15)
        p.poner(burbuja(tono), t + .05, .3, -.3, .25)
    p.poner(aire(.75, 2200, 240, .7), FIN, .42, eco=.4)           # la tabla se pliega
    p.poner(golpe_sordo(58), FIN + .66, .5, eco=.2)
    p.poner(madera(200, .12), FIN + .74, .4, eco=.25)
    return p.mezclar()


# ── la voz ─────────────────────────────────────────────────────────
def voz():
    total = np.zeros(int(HZ * DUR))
    for i, t in enumerate(VOZ, 1):
        hz, x = wavfile.read(AQUI / "voz" / f"{i}.wav")
        x = filtrar(resample_poly(x / 32768, HZ, hz), "high", 85)
        x = x + .35 * filtrar(x, "high", 3000)                    # un poco de claridad
        volumen = np.sqrt(lfilter([.0006], [1, -.9994], x ** 2) + 1e-9)
        x = x * (np.maximum(volumen, .06) / .06) ** -.45          # compresor suave
        j = int(t * HZ)
        total[j:j + len(x)] += x[:len(total) - j]
    return total


def main(salida: str) -> None:
    v, m, e = voz(), musica(), efectos()
    v *= .115 / nivel(v[np.abs(v) > .01])
    m *= .04 / nivel(m)
    e *= .42 / np.abs(e).max()
    # Mientras habla, la música baja 12 dB y los efectos 2
    habla = lfilter([1 / (.12 * HZ)], [1, 1 / (.12 * HZ) - 1], (np.abs(v) > .012).astype(float))
    habla = np.convolve(np.clip(habla * 2.2, 0, 1), np.ones(4800) / 4800, "same")[:, None]
    mezcla = .95 * v[:, None] + m * 10 ** (-12 * habla / 20) + e * 10 ** (-2 * habla / 20)
    mezcla *= np.minimum(1, (DUR - tiempo(DUR)) / .7)[:, None]
    mezcla *= min(1, .9 / np.abs(mezcla).max())
    wavfile.write(salida, HZ, (mezcla * 32767).astype(np.int16))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
