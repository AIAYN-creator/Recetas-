#!/usr/bin/env python3
"""Valida el recetario. Es lo que se ejecuta en cada Pull Request.

Uso:
    python scripts/validar_recetas.py

Comprueba lo que es fácil romper a mano y difícil de ver a ojo:

1. Que los datos de cada receta estén completos y tengan valores válidos.
2. Que la tabla sea un rectángulo perfecto: con rowspan y colspan es muy fácil
   dejar un hueco y descuadrar todas las columnas.
3. Que siga la notación de Cooking for Engineers, con las acciones anidadas, y que
   los pasos vayan de 1 a N sin saltos.
4. Que ninguna página traiga código ajeno.
5. Que todo lo generado esté al día, es decir, que se haya ejecutado construir.py.

Lo que NO comprueba es si los alérgenos y la dieta son ciertos. Eso lo revisa una
persona, a propósito: un aviso automático daría una confianza que no merece.

Sale con código 1 si hay errores. Solo usa la librería estándar de Python 3.
"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from construir import (
    BLOQUES_A_MANO, DIR_RECETAS, INDICE, PLANTILLA, RAIZ, ErrorReceta,
    accion_de, bloque, leer, leer_receta, leer_tabla, montar, montar_indice, orden,
)

ARREGLO = "Ejecuta `python scripts/construir.py`"

errores: list[str] = []
avisos: list[str] = []


def error(msg: str) -> None:
    errores.append(msg)


def aviso(msg: str) -> None:
    avisos.append(msg)


# --------------------------------------------------------------------------
# Tabla, pasos y cantidades
# --------------------------------------------------------------------------

def validar_tabla(nombre: str, tabla: str) -> None:
    celdas, finales = leer_tabla(tabla)
    if not celdas:
        error(f"{nombre}: no encuentro ninguna tabla con filas.")
        return

    ancho = max(finales)
    for f, fin in enumerate(finales):
        if fin != ancho:
            error(
                f"{nombre}: la fila {f + 1} de la tabla ocupa {fin} columnas y la tabla tiene {ancho}. "
                f'Faltan {ancho - fin} celdas (normalmente <td class="gap"></td>).'
            )
    for c in celdas:
        if "full" in c["clases"] and c["colspan"] != ancho:
            error(
                f'{nombre}: la fila {c["fila"] + 1} usa class="full" con colspan={c["colspan"]}, '
                f"pero la tabla tiene {ancho} columnas."
            )
        if c["fila"] + c["rowspan"] > len(finales):
            error(f'{nombre}: una celda de la fila {c["fila"] + 1} tiene un rowspan que se sale de la tabla.')

    pasos = {c["paso"] for c in celdas if c["paso"] is not None}
    if not pasos:
        error(f"{nombre}: ninguna celda tiene data-step; la navegación por pasos no funcionará.")
    elif faltan := sorted(set(range(1, max(pasos) + 1)) - pasos):
        error(f"{nombre}: faltan los pasos {faltan} (la numeración debe ser 1..N sin saltos).")


def validar_forma(nombre: str, tabla: str) -> None:
    """La notación de Cooking for Engineers: cada acción abarca todo lo que lleva dentro."""
    celdas, finales = leer_tabla(tabla)
    ingredientes = [c for c in celdas if "ing" in c["clases"]]
    acciones = [c for c in celdas if c["paso"] and "full" not in c["clases"]]
    if not ingredientes or not acciones:
        error(f"{nombre}: la tabla necesita ingredientes (td.ing) y acciones con data-step.")
        return

    primera = min(c["fila"] for c in ingredientes)
    for c in celdas:
        if "full" in c["clases"] and c["fila"] > primera:
            error(f'{nombre}: la fila entera {c["fila"] + 1} tiene que ir arriba, antes de los ingredientes.')
        if "gap" in c["clases"] and not accion_de(c, celdas):
            error(f'{nombre}: el hueco de la fila {c["fila"] + 1} no lleva a ninguna acción a su derecha.')

    def filas(c: dict) -> set[int]:
        return set(range(c["fila"], c["fila"] + c["rowspan"]))

    for a in acciones:
        for b in acciones:
            if a["col"] < b["col"] and filas(a) & filas(b) and not filas(a) <= filas(b):
                error(
                    f'{nombre}: el paso {b["paso"]} (fila {b["fila"] + 1}) recoge solo una parte del paso '
                    f'{a["paso"]}. Una acción tiene que abarcar entera cada mezcla que lleva dentro.'
                )
    ultima = max(acciones, key=lambda c: c["col"])
    if filas(ultima) != set(range(primera, len(finales))):
        error(f"{nombre}: la última acción tiene que abarcar todos los ingredientes.")


def validar_cantidades(nombre: str, texto: str) -> None:
    for attrs in re.findall(r'<span class="qty"([^>]*)>', texto):
        if not re.search(r'data-base="\d+(\.\d+)?"', attrs):
            error(f'{nombre}: hay un <span class="qty"> sin un data-base numérico: {attrs.strip()}')
        if "data-unit=" not in attrs:
            aviso(f'{nombre}: hay un <span class="qty"> sin data-unit.')


def validar_subtitulo(nombre: str, titulo: str, minutos: int) -> None:
    subtitulo = re.search(r'<p class="subtitle">(.*?)</p>', titulo, re.S)
    if not subtitulo:
        error(f'{nombre}: falta el <p class="subtitle"> en el bloque TITULO.')
        return
    m = re.search(r"(\d+)\s*min", subtitulo[1])
    if not m:
        aviso(f"{nombre}: el subtítulo no dice los minutos; no puedo contrastar receta:tiempo.")
    elif int(m[1]) != minutos:
        error(f"{nombre}: el subtítulo dice {m[1]} min y receta:tiempo dice {minutos}.")


# --------------------------------------------------------------------------
# Seguridad: que en una receta no se cuele código
# --------------------------------------------------------------------------

ETIQUETAS_PROHIBIDAS = {
    "iframe", "object", "embed", "form", "base", "applet", "frame", "svg", "math", "template",
}
ORIGENES_PERMITIDOS = ("https://fonts.googleapis.com",)
# Atributos que cargan algo por sí solos o ejecutan código al pulsarlos
ATRIBUTOS_URL = {"src", "srcset", "href", "xlink:href", "action", "formaction", "poster", "data", "background"}


class SeguridadParser(HTMLParser):
    """Anota todo lo que podría ejecutar código o cargar recursos de fuera."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problemas: list[str] = []
        self.scripts: list[str] = []
        self.en_script = False

    def handle_starttag(self, tag, attrs):
        if tag in ETIQUETAS_PROHIBIDAS:
            self.problemas.append(f"usa <{tag}>, que no está permitido")
        if tag == "script":
            self.en_script = True
            self.scripts.append("")
        for clave, valor in attrs:
            # Los navegadores ignoran espacios y saltos dentro de "java script:"
            limpio = re.sub(r"[\x00-\x20]+", "", valor or "").lower()
            if clave.startswith("on"):
                self.problemas.append(f"<{tag}> lleva el atributo {clave}, que ejecuta código")
            elif clave == "http-equiv":
                self.problemas.append(f"<{tag}> lleva http-equiv, que puede redirigir la página")
            elif clave == "style" and ("url(" in limpio or "\\" in limpio):
                self.problemas.append(f"<{tag}> carga recursos desde su atributo style")
            elif clave in ATRIBUTOS_URL:
                if tag == "script":
                    self.problemas.append("carga un <script> externo")
                elif re.match(r"(javascript|data|vbscript):", limpio):
                    self.problemas.append(f"<{tag}> tiene un {clave} que ejecuta código")
                elif tag == "a" and limpio.startswith("https://"):
                    pass  # enlazar a otra web no carga nada: se ve al revisar
                elif re.match(r"([a-z][a-z0-9+.-]*:|[/\\]{2})", limpio) and not any(
                    limpio == o or limpio.startswith(o + "/") for o in ORIGENES_PERMITIDOS
                ):
                    self.problemas.append(f"<{tag}> carga algo de fuera: {valor}")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "script":
            self.en_script = False

    def handle_data(self, data):
        if self.en_script:
            self.scripts[-1] += data


def validar_seguridad(nombre: str, texto: str) -> None:
    parser = SeguridadParser()
    parser.feed(texto)
    parser.close()
    for problema in parser.problemas:
        error(f"{nombre}: {problema}.")
    if len(parser.scripts) != 1:
        error(f"{nombre}: tiene {len(parser.scripts)} <script>; debe haber exactamente uno.")
    for css in re.findall(r"<style[^>]*>(.*?)</style>", texto, re.S | re.I):
        if re.search(r"url\s*\(|@import|\\\\", css, re.I):
            error(f"{nombre}: los estilos cargan recursos con url() o @import.")


def validar_bloques(nombre: str, texto: str) -> None:
    """Lo escrito a mano es contenido: ni estilos ni scripts, que son de la plantilla."""
    for b in BLOQUES_A_MANO:
        if re.search(r"<\s*/?\s*(script|style|link)\b", bloque(texto, b), re.I):
            error(f"{nombre}: el bloque {b} lleva <script>, <style> o <link>. Eso va solo en la plantilla.")


# --------------------------------------------------------------------------

def validar_receta(ruta: Path) -> dict | None:
    nombre = ruta.relative_to(RAIZ).as_posix()
    texto = leer(ruta)
    validar_seguridad(nombre, texto)
    try:
        receta = leer_receta(ruta)
        validar_bloques(nombre, texto)
        validar_tabla(nombre, bloque(texto, "TABLA"))
        validar_forma(nombre, bloque(texto, "TABLA"))
        validar_cantidades(nombre, texto)
        validar_subtitulo(nombre, bloque(texto, "TITULO"), receta["tiempo"])
        if montar(ruta, receta) != texto:
            error(f"{nombre}: no coincide con la plantilla o con sus datos. {ARREGLO}.")
    except ErrorReceta as e:
        error(f"{nombre}: {e}.")
        return None
    return receta


def main() -> int:
    archivos = sorted(DIR_RECETAS.glob("*.html"))
    recetas = [r for r in map(validar_receta, archivos) if r]
    # La plantilla también: si se rompe, todas las recetas nuevas nacerían rotas
    validar_receta(PLANTILLA)

    validar_seguridad("index.html", leer(INDICE))
    if len(recetas) == len(archivos):
        try:
            if montar_indice(sorted(recetas, key=orden)) != leer(INDICE):
                error(f"index.html: la lista de recetas no está al día. {ARREGLO}.")
        except ErrorReceta as e:
            error(f"{e}.")

    for a in dict.fromkeys(avisos):
        print(f"  aviso  {a}")
    errores[:] = dict.fromkeys(errores)  # el mismo fallo no se cuenta dos veces
    for e in errores:
        print(f"  ERROR  {e}")
    print(f"\n{len(archivos)} recetas")
    if errores:
        print(f"{len(errores)} error(es). Corrígelos antes de abrir el PR.")
        return 1
    print("Todo correcto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
