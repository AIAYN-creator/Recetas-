#!/usr/bin/env python3
"""Construye el recetario a partir de lo que declara cada receta.

Uso:
    python scripts/construir.py                 escribe los cambios
    python scripts/construir.py --sin-imagenes  no redibuja las vistas previas

De cada archivo de recetas/ solo se escriben a mano cuatro bloques: DATOS,
TITULO, TABLA y NOTAS. Este script:

    1. vuelve a montar la página con esos bloques sobre la plantilla, así que un
       cambio de diseño en la plantilla llega a todas las recetas;
    2. escribe la ficha, el <title> y los metadatos para compartir el enlace;
    3. regenera la lista de recetas de index.html;
    4. dibuja la vista previa de cada receta (solo esto necesita Pillow).

Ejecutarlo dos veces seguidas no cambia nada: el validador lo aprovecha para
comprobar que nadie se ha olvidado de ejecutarlo.
"""

from __future__ import annotations

import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):  # que los acentos salgan bien en la consola de Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
INDICE = RAIZ / "index.html"
DIR_RECETAS = RAIZ / "recetas"
PLANTILLA = RAIZ / "plantilla" / "receta-plantilla.html"
SITIO = "https://aiayn-creator.github.io/Recetas-/"

# Los 14 de la normativa europea, en el orden en que salen en los filtros
ALERGENOS = {
    "gluten": "Gluten", "crustaceos": "Crustáceos", "huevo": "Huevo", "pescado": "Pescado",
    "cacahuete": "Cacahuete", "soja": "Soja", "lacteos": "Lácteos",
    "frutos_cascara": "Frutos de cáscara", "apio": "Apio", "mostaza": "Mostaza",
    "sesamo": "Sésamo", "sulfitos": "Sulfitos", "altramuces": "Altramuces", "moluscos": "Moluscos",
}
DIETAS = {"ninguna": "", "vegetariana": "Vegetariana", "vegana": "Vegana"}
BLOQUES_A_MANO = ("DATOS", "TITULO", "TABLA", "NOTAS")


class ErrorReceta(Exception):
    """Algo que falta o no se entiende en una receta."""


# --------------------------------------------------------------------------
# Archivos y bloques
# --------------------------------------------------------------------------

def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")  # normaliza los saltos de línea


def escribir(ruta: Path, texto: str) -> bool:
    """Guarda respetando los saltos de línea que ya tuviera. Dice si ha cambiado algo."""
    if ruta.exists():
        if leer(ruta) == texto:
            return False
        if b"\r\n" in ruta.read_bytes():
            texto = texto.replace("\n", "\r\n")
    ruta.write_bytes(texto.encode("utf-8"))
    return True


def patron(nombre: str) -> re.Pattern:
    return re.compile(rf"<!-- {nombre} -->\n(.*?)<!-- FIN {nombre} -->", re.S)


def bloque(texto: str, nombre: str) -> str:
    hallados = patron(nombre).findall(texto)
    if len(hallados) != 1:
        raise ErrorReceta(f"tiene que haber un bloque <!-- {nombre} --> ... <!-- FIN {nombre} -->, y solo uno")
    return hallados[0]


def cambiar_bloque(texto: str, nombre: str, contenido: str) -> str:
    return patron(nombre).sub(
        lambda _: f"<!-- {nombre} -->\n{contenido}<!-- FIN {nombre} -->", texto, count=1)


# --------------------------------------------------------------------------
# La tabla como rejilla
# --------------------------------------------------------------------------

class TablaParser(HTMLParser):
    """Lee las filas y celdas de la primera <table>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.en_tabla = self.tabla_hecha = False
        self.filas: list[list[dict]] = []

    def handle_starttag(self, tag, attrs):
        atributos = dict(attrs)
        if tag == "table" and not self.tabla_hecha:
            self.en_tabla = True
        elif tag == "tr" and self.en_tabla:
            self.filas.append([])
        elif tag in ("td", "th") and self.en_tabla and self.filas:
            def entero(clave: str) -> int:
                valor = atributos.get(clave) or "1"
                return max(1, int(valor)) if valor.isdigit() else 1

            paso = atributos.get("data-step") or ""
            self.filas[-1].append({
                "colspan": entero("colspan"),
                "rowspan": entero("rowspan"),
                "clases": (atributos.get("class") or "").split(),
                "paso": int(paso) if paso.isdigit() else None,
            })

    def handle_endtag(self, tag):
        if tag == "table" and self.en_tabla:
            self.en_tabla, self.tabla_hecha = False, True


def leer_tabla(texto: str) -> tuple[list[dict], list[int]]:
    """Devuelve las celdas con su columna y fila reales, y dónde acaba cada fila."""
    parser = TablaParser()
    parser.feed(texto)
    ocupadas: set[tuple[int, int]] = set()
    celdas, finales = [], []
    for f, fila in enumerate(parser.filas):
        col = 0
        for celda in fila:
            while (f, col) in ocupadas:
                col += 1
            for df in range(celda["rowspan"]):
                for dc in range(celda["colspan"]):
                    ocupadas.add((f + df, col + dc))
            celdas.append({**celda, "fila": f, "col": col})
            col += celda["colspan"]
        # La fila puede terminar en celdas que vienen de un rowspan anterior
        while (f, col) in ocupadas:
            col += 1
        finales.append(col)
    return celdas, finales


def accion_de(hueco: dict, celdas: list[dict]) -> dict | None:
    """La acción que está justo a la derecha de un hueco."""
    col = hueco["col"] + hueco["colspan"]
    for c in celdas:
        if c["col"] == col and c["paso"] and c["fila"] <= hueco["fila"] < c["fila"] + c["rowspan"]:
            return c
    return None


def silueta(texto: str) -> dict:
    """La tabla reducida a rectángulos: el dibujo de la tarjeta y de la vista previa."""
    celdas, finales = leer_tabla(texto)
    cols = max(finales, default=1)

    def tono(c: dict) -> str:
        """Ingrediente, fila entera, último paso o acción (1 a 5, más oscura cuanto más tarde)."""
        for clase, letra in (("ing", "i"), ("full", "f"), ("final", "z")):
            if clase in c["clases"]:
                return letra
        return str(1 + min(4, 5 * (c["col"] - 1) // max(1, cols - 2)))

    dibujo = []
    for c in celdas:
        hueco = "gap" in c["clases"]
        # Un hueco se pinta del color de la acción que lo recoge, y pegado a ella
        color = accion_de(c, celdas) if hueco else c
        if color:
            dibujo.append([c["col"], c["fila"], c["colspan"], c["rowspan"], tono(color), int(hueco)])
    return {"cols": cols, "rows": len(finales) or 1, "cells": dibujo}


# --------------------------------------------------------------------------
# Una receta
# --------------------------------------------------------------------------

def texto_plano(fragmento: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragmento)).strip()


def leer_receta(ruta: Path) -> dict:
    texto = leer(ruta)
    metas = {
        clave: html.unescape(valor).strip()
        for clave, valor in re.findall(r'<meta name="receta:([a-z-]+)" content="([^"]*)">', bloque(texto, "DATOS"))
    }
    for clave in ("tiempo", "preparacion", "alergenos", "dieta"):
        if not metas.get(clave):
            raise ErrorReceta(f'falta <meta name="receta:{clave}" content="..."> en el bloque DATOS')
    sobran = set(metas) - {"tiempo", "preparacion", "alergenos", "aviso-alergenos", "dieta",
                           "raciones", "raciones-nombre", "raciones-salto"}
    if sobran:
        raise ErrorReceta(f"no conozco estos datos: {', '.join(sorted(sobran))}")
    if not metas["tiempo"].isdigit():
        raise ErrorReceta("receta:tiempo tiene que ser un número entero de minutos")
    raciones, salto = metas.get("raciones", "4"), metas.get("raciones-salto", "1")
    if not (raciones.isdigit() and salto.isdigit() and int(raciones) and int(salto)):
        raise ErrorReceta("receta:raciones y receta:raciones-salto tienen que ser números enteros mayores que cero")
    if metas["dieta"] not in DIETAS:
        raise ErrorReceta(f"receta:dieta es '{metas['dieta']}'; valores válidos: {', '.join(DIETAS)}")

    alergenos = [] if metas["alergenos"] == "ninguno" else [a.strip() for a in metas["alergenos"].split(",")]
    for a in alergenos:
        if a not in ALERGENOS:
            raise ErrorReceta(f"alérgeno desconocido: '{a}'")

    titulo = re.search(r"<h1>(.*?)</h1>", bloque(texto, "TITULO"), re.S)
    if not titulo or not texto_plano(titulo[1]):
        raise ErrorReceta("falta el <h1> en el bloque TITULO")
    return {
        "titulo": texto_plano(titulo[1]),
        "archivo": ruta.relative_to(RAIZ).as_posix(),
        "tiempo": int(metas["tiempo"]),
        "preparacion": "" if metas["preparacion"] == "no" else metas["preparacion"],
        "alergenos": alergenos,
        "aviso": metas.get("aviso-alergenos", ""),
        "dieta": metas["dieta"],
        "raciones": int(raciones),
        "raciones_nombre": metas.get("raciones-nombre", "Comensales"),
        "raciones_salto": int(salto),
        "silueta": silueta(bloque(texto, "TABLA")),
    }


def ficha(r: dict) -> str:
    def dato(nombre: str, valor: str, clase: str = "") -> str:
        clase = f' class="{clase}"' if clase else ""
        return f"  <div{clase}><dt>{nombre}</dt><dd>{html.escape(valor)}</dd></div>\n"

    filas = dato("Tiempo activo", f"{r['tiempo']} min")
    if r["preparacion"]:
        filas += dato("Requiere preparación previa", r["preparacion"], "aviso")
    if DIETAS[r["dieta"]]:
        filas += dato("Dieta", DIETAS[r["dieta"]])
    filas += dato("Alérgenos", ", ".join(ALERGENOS[a] for a in r["alergenos"]) or "Ninguno declarado")
    if r["aviso"]:
        filas += dato("Ojo con los alérgenos", r["aviso"], "aviso")
    return f'<dl class="ficha">\n{filas}</dl>\n'


def selector_raciones(r: dict) -> str:
    return f"""<div class="servings">
  <label for="servingsInput">{html.escape(r['raciones_nombre'])}</label>
  <button type="button" id="minusBtn" aria-label="Menos">−</button>
  <input type="number" id="servingsInput" value="{r['raciones']}" data-base="{r['raciones']}" min="1" step="{r['raciones_salto']}" inputmode="numeric">
  <button type="button" id="plusBtn" aria-label="Más">+</button>
</div>
"""


def ruta_imagen(r: dict) -> str:
    propia = f"assets/social/{Path(r['archivo']).stem}.png"
    return propia if (RAIZ / propia).exists() else "assets/banner.png"


def social(r: dict) -> str:
    t = html.escape(r["titulo"])
    partes = [f"{r['tiempo']} min", r["preparacion"], DIETAS[r["dieta"]]]
    d = html.escape(" · ".join(p for p in partes if p) + ". Paso a paso, en una sola tabla.")
    return f"""<title>{t}</title>
<meta name="description" content="{d}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Mi Recetario">
<meta property="og:locale" content="es_ES">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{SITIO}{r['archivo']}">
<meta property="og:image" content="{SITIO}{ruta_imagen(r)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{t}">
<meta name="twitter:card" content="summary_large_image">
"""


def montar(ruta: Path, r: dict) -> str:
    """La página completa: el marco de la plantilla con los bloques de la receta."""
    propio, pagina = leer(ruta), leer(PLANTILLA)
    if ruta != PLANTILLA:
        pagina = re.sub(r"<!-- AYUDA\n.*?FIN AYUDA -->\n", "", pagina, count=1, flags=re.S)
        for nombre in BLOQUES_A_MANO:
            pagina = cambiar_bloque(pagina, nombre, bloque(propio, nombre))
    pagina = cambiar_bloque(pagina, "SOCIAL", social(r))
    pagina = cambiar_bloque(pagina, "RACIONES", selector_raciones(r))
    return cambiar_bloque(pagina, "FICHA", ficha(r))


# --------------------------------------------------------------------------
# El índice
# --------------------------------------------------------------------------

GENERADO = re.compile(r"(  // GENERADO[^\n]*\n).*?(  // FIN GENERADO)", re.S)


def montar_indice(recetas: list[dict]) -> str:
    def js(valor) -> str:
        # "<" escapado: un título nunca puede cerrar el <script>
        return json.dumps(valor, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    alergenos = [{"id": k, "label": v} for k, v in ALERGENOS.items()]
    filas = "".join(
        "    " + js({
            "title": r["titulo"], "file": r["archivo"], "time": r["tiempo"], "prep": r["preparacion"],
            "diet": r["dieta"], "allergens": r["alergenos"], "notice": r["aviso"], "table": r["silueta"],
        }) + ",\n"
        for r in recetas
    )
    nuevo = f"  const ALLERGENS = {js(alergenos)};\n  const RECIPES = [\n{filas}  ];\n"
    texto, veces = GENERADO.subn(lambda m: m[1] + nuevo + m[2], leer(INDICE))
    if veces != 1:
        raise ErrorReceta("index.html: no encuentro el bloque // GENERADO ... // FIN GENERADO")
    return texto


def orden(r: dict) -> str:
    return r["titulo"].lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))


# --------------------------------------------------------------------------

def main() -> int:
    recetas, fallos = [], 0
    for ruta in [*sorted(DIR_RECETAS.glob("*.html")), PLANTILLA]:
        try:
            r = leer_receta(ruta)
            if ruta != PLANTILLA:
                recetas.append(r)
        except ErrorReceta as e:
            print(f"  ERROR  {ruta.relative_to(RAIZ).as_posix()}: {e}.")
            fallos += 1
    if fallos:
        print("No he escrito nada. Corrige eso y vuelve a ejecutarme.")
        return 1
    recetas.sort(key=orden)

    if "--sin-imagenes" not in sys.argv:
        try:
            import imagenes
            imagenes.dibujar_recetas(recetas)
        except (ImportError, OSError):
            print("  Sin Pillow o sin las fuentes de Windows: no dibujo las vistas previas.")

    cambios = [
        ruta for ruta, texto in
        [(RAIZ / r["archivo"], montar(RAIZ / r["archivo"], r)) for r in recetas]
        + [(PLANTILLA, montar(PLANTILLA, leer_receta(PLANTILLA))), (INDICE, montar_indice(recetas))]
        if escribir(ruta, texto)
    ]
    for ruta in cambios:
        print(f"  actualizado  {ruta.relative_to(RAIZ).as_posix()}")
    print(f"{len(recetas)} recetas · {len(cambios)} archivo(s) actualizados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
