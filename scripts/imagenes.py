#!/usr/bin/env python3
"""Dibuja el logo, los iconos, el banner y la vista previa de cada receta.

Uso:
    python scripts/imagenes.py      logo, iconos y banner
    python scripts/construir.py     llama a dibujar_recetas() para las recetas

La marca es una paella vista desde arriba con la cuchara puesta como la aguja de
un reloj: cocina y tiempo, que es lo que cuenta cada tabla.

Necesita Pillow y las fuentes de Windows. No se ejecuta en CI: las imágenes van
versionadas.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# --- los colores del CSS ---
COBALTO = "#1f47a6"
COBALTO_MEDIO = "#4a70cc"
AZAFRAN = "#ffc021"
TOMATE = "#d23a22"
BLANCO = "#ffffff"
TINTA = "#14203a"
SUAVE = "#d3dff6"

FUENTE_TITULO = "C:/Windows/Fonts/seguibl.ttf"
FUENTE_TEXTO = "C:/Windows/Fonts/seguisb.ttf"
NOMBRE = "Mi Recetario"
LEMA = "Recetas que se leen de un vistazo"

SS = 4  # se dibuja a 4x y se reduce, que Pillow no suaviza los bordes

# --- la marca, en una rejilla de 64x64 ---
CENTRO = 32
ANGULO = 38           # la cuchara apunta a la una y pico
MANGO = (3, 25)       # desde dónde y hasta dónde va el mango, medido desde el centro
PALA = (-6, 5.2, 7.4) # centro sobre el eje, semiancho y semilargo


def girar(x: float, y: float) -> tuple[float, float]:
    """Pasa de coordenadas de la cuchara (y hacia la punta del mango) a la rejilla."""
    a = math.radians(ANGULO)
    return CENTRO + x * math.cos(a) + y * math.sin(a), CENTRO + x * math.sin(a) - y * math.cos(a)


def marca_svg() -> str:
    x1, y1 = girar(0, MANGO[0] - 4)
    x2, y2 = girar(0, MANGO[1])
    px, py = girar(0, PALA[0])
    return f'''  <rect width="64" height="64" rx="13" fill="{COBALTO}"/>
  <g fill="none" stroke="{BLANCO}" stroke-width="3.6">
    <circle cx="9.6" cy="32" r="4.6"/>
    <circle cx="54.4" cy="32" r="4.6"/>
  </g>
  <circle cx="32" cy="32" r="21" fill="{BLANCO}"/>
  <circle cx="32" cy="32" r="17.2" fill="{AZAFRAN}"/>
  <line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{TOMATE}" stroke-width="4.2" stroke-linecap="round"/>
  <ellipse cx="{px:.2f}" cy="{py:.2f}" rx="{PALA[1]}" ry="{PALA[2]}" transform="rotate({ANGULO} {px:.2f} {py:.2f})" fill="{TOMATE}"/>'''


def dibujar_marca(draw, x0: float, y0: float, lado: float, fondo: bool = True) -> None:
    """Dibuja la marca con la esquina superior izquierda en (x0, y0), en píxeles del lienzo."""
    k = lado / 64

    def p(x, y):
        return x0 + x * k, y0 + y * k

    def circulo(cx, cy, r, **kw):
        draw.ellipse([*p(cx - r, cy - r), *p(cx + r, cy + r)], **kw)

    if fondo:
        draw.rounded_rectangle([x0, y0, x0 + lado, y0 + lado], radius=13 * k, fill=COBALTO)
    for cx in (9.6, 54.4):
        circulo(cx, 32, 6.4, outline=BLANCO, width=max(1, round(3.6 * k)))
    circulo(32, 32, 21, fill=BLANCO)
    circulo(32, 32, 17.2, fill=AZAFRAN)
    desde, hasta = MANGO[0] - 4, MANGO[1]
    draw.polygon([p(*girar(*q)) for q in ((-2.1, desde), (2.1, desde), (2.1, hasta), (-2.1, hasta))], fill=TOMATE)
    circulo(*girar(0, hasta), 2.1, fill=TOMATE)
    draw.polygon([
        p(*girar(PALA[1] * math.cos(t), PALA[0] + PALA[2] * math.sin(t)))
        for t in (math.radians(g) for g in range(0, 360, 4))
    ], fill=TOMATE)


# --------------------------------------------------------------------------

def lienzo(ancho: int, alto: int, fondo=(0, 0, 0, 0)):
    img = Image.new("RGBA", (ancho * SS, alto * SS), fondo)
    return img, ImageDraw.Draw(img)


def guardar(img, ancho: int, alto: int, destino: Path, colores: int = 0) -> None:
    img = img.resize((ancho, alto), Image.LANCZOS)
    if colores:
        img = img.convert("RGB").quantize(colores, dither=Image.Dither.NONE)
    img.save(destino, optimize=True)


def fuente(ruta: str, tam: float):
    return ImageFont.truetype(ruta, round(tam * SS))


def en_lineas(draw, texto: str, fnt, ancho_max: float) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if actual and draw.textlength(prueba, font=fnt) > ancho_max:
            lineas.append(actual)
            actual = palabra
        else:
            actual = prueba
    return [*lineas, actual]


def dibujar_tabla(draw, tabla: dict, x0: float, y0: float, ancho: float, alto: float) -> None:
    """La silueta de una receta, la misma que sale en las tarjetas del índice."""
    colores = {"i": COBALTO_MEDIO, "f": COBALTO_MEDIO, "z": AZAFRAN,
               "1": "#7f9ee0", "2": "#9fb7ea", "3": "#bfcff3", "4": "#dfe7fa", "5": BLANCO}
    w, h, junta = ancho / tabla["cols"], alto / tabla["rows"], 6
    for x, y, cw, ch, tipo, hueco in tabla["cells"]:
        draw.rectangle(
            [(x0 + x * w) * SS, (y0 + y * h) * SS,
             (x0 + (x + cw) * w - (0 if hueco else junta)) * SS, (y0 + (y + ch) * h - junta) * SS],
            fill=colores[tipo])


def dibujar_portada(titulo: str, detalle: str, tabla: dict, destino: Path, firma: bool = True) -> None:
    """1200x630: el texto a la izquierda y la tabla a la derecha."""
    img, draw = lienzo(1200, 630, COBALTO)
    izquierda, ancho_texto = 64, 590
    for tam in range(94, 38, -2):
        fnt = fuente(FUENTE_TITULO, tam)
        lineas = en_lineas(draw, titulo, fnt, ancho_texto * SS)
        cabe = all(draw.textlength(l, font=fnt) <= ancho_texto * SS for l in lineas)
        if cabe and len(lineas) * tam * 1.1 <= 290:
            break

    detalles = en_lineas(draw, detalle, fuente(FUENTE_TEXTO, 30), ancho_texto * SS)
    alto_marca = 96 if firma else 150
    total = alto_marca + 26 + len(lineas) * tam * 1.1 + 22 + len(detalles) * 40
    y = (630 - total) / 2
    # Sin el cuadro cobalto, que aquí el fondo ya lo es: se recorta su margen
    dibujar_marca(draw, (izquierda - alto_marca * .05) * SS, y * SS, alto_marca * SS, fondo=False)
    if firma:
        draw.text(((izquierda + alto_marca + 14) * SS, (y + alto_marca / 2) * SS), NOMBRE,
                  font=fuente(FUENTE_TEXTO, 30), fill=SUAVE, anchor="lm")
    y += alto_marca + 26
    for linea in lineas:
        draw.text((izquierda * SS, y * SS), linea, font=fnt, fill=BLANCO, anchor="la")
        y += tam * 1.1
    y += 22
    for linea in detalles:
        draw.text((izquierda * SS, y * SS), linea, font=fuente(FUENTE_TEXTO, 30), fill=AZAFRAN, anchor="la")
        y += 40
    dibujar_tabla(draw, tabla, 712, 90, 430, 450)
    guardar(img, 1200, 630, destino, 128)


def dibujar_recetas(recetas: list[dict]) -> None:
    """Una vista previa por receta. Los alérgenos no salen a propósito: WhatsApp
    guarda la imagen en caché, y un dato de salud no puede quedarse viejo."""
    destino = ASSETS / "social"
    destino.mkdir(parents=True, exist_ok=True)
    for r in recetas:
        detalle = [f"{r['tiempo']} min"]
        if r["dieta"] != "ninguna":
            detalle.append(r["dieta"].capitalize())
        if r["preparacion"]:
            detalle.append("Con preparación previa")
        dibujar_portada(r["titulo"], " · ".join(detalle), r["silueta"],
                        destino / f"{Path(r['archivo']).stem}.png")


# Una receta inventada y legible, para el banner
TABLA_BANNER = {"cols": 5, "rows": 6, "cells": [
    *[[0, f, 1, 1, "i", 0] for f in range(6)],
    [1, 0, 1, 2, "1", 0], [2, 0, 1, 3, "3", 0], [1, 2, 1, 1, "3", 1],
    [1, 3, 1, 2, "1", 0], [3, 0, 1, 5, "5", 0], [2, 3, 1, 2, "5", 1],
    [4, 0, 1, 6, "z", 0], [1, 5, 3, 1, "z", 1],
]}


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="{NOMBRE}">\n{marca_svg()}\n</svg>\n'
    (ASSETS / "icono.svg").write_text(svg, encoding="utf-8", newline="\n")
    for lado in (32, 180, 512):
        img, draw = lienzo(lado, lado)
        dibujar_marca(draw, 0, 0, lado * SS)
        guardar(img, lado, lado, ASSETS / f"icono-{lado}.png")
    dibujar_portada(NOMBRE, LEMA, TABLA_BANNER, ASSETS / "banner.png", firma=False)
    print("  icono.svg, icono-32/180/512.png y banner.png")


if __name__ == "__main__":
    main()
