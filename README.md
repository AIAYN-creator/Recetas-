<p align="center">
  <img src="assets/icono-512.png" alt="" width="120">
</p>

<h1 align="center">Mi Recetario</h1>

<p align="center">
  Recetas que se leen de un vistazo.<br>
  <a href="https://aiayn-creator.github.io/Recetas-/"><strong>Abrir el recetario →</strong></a>
</p>

<p align="center">
  <a href="https://aiayn-creator.github.io/Recetas-/assets/teaser.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="assets/captura.png">
      <img src="assets/teaser.webp" width="100%" alt="Una receta escrita en un párrafo larguísimo se ordena sola en una tabla. Después, el botón Siguiente ilumina cada paso y las cantidades cambian al pasar de 4 a 6 comensales.">
    </picture>
  </a>
  <br>
  <a href="https://aiayn-creator.github.io/Recetas-/assets/teaser.mp4">▶ Verlo con música y narración (25 s)</a>
</p>

Cada receta es una sola tabla. A la izquierda, los ingredientes; hacia la
derecha, lo que se hace con ellos. Cada acción abarca todo lo que lleva dentro,
así que se ve qué va junto, qué se hace en paralelo y qué tiene que esperar. Es la
notación de [Cooking for Engineers](https://www.cookingforengineers.com/).

- **Paso a paso.** Con *Siguiente* se ilumina el paso actual, y abajo lees qué hay
  que hacer y qué ingredientes entran. La pantalla no se apaga mientras cocinas.
- **A tu pantalla.** La tabla se ajusta para que quepa entera, y puedes acercarla o alejarla.
- **Cantidades a medida**, para los comensales que seáis o las galletas que quieras.
- **Sin sorpresas.** Alérgenos, dieta y preparación previa, a la vista antes de empezar.

No hay que instalar nada ni tener cuenta: se abre el enlace y ya está. En el
[manual](USAGE.md) está todo lo demás.

> Los alérgenos están declarados a mano y las trazas dependen de la marca que
> compres. Si hay una alergia de por medio, lee siempre la etiqueta.

## Proponer una receta

- **Sin saber HTML:** [abre un issue](https://github.com/AIAYN-creator/Recetas-/issues/new/choose)
  y escríbela en texto normal.
- **Con HTML:** copia la plantilla, rellénala y abre un Pull Request. La guía es
  [CONTRIBUTING.md](CONTRIBUTING.md).

Todas las reviso yo antes de publicarlas. Ni las mejores intenciones libran de que
a una paella se le cuele el chorizo.

## Cómo funciona por dentro

HTML, CSS y JavaScript sin dependencias, servidos por GitHub Pages desde `main`.
No hay servidor, base de datos ni cuentas, y es a propósito: cero mantenimiento y
nada que se pueda caer.

Cada receta es un archivo de `recetas/` en el que solo se escriben a mano sus
datos, su tabla y sus notas. El resto lo monta un script a partir de la plantilla:

```bash
python scripts/construir.py          # monta las páginas, el índice y las vistas previas
python scripts/validar_recetas.py    # comprueba que todo cuadra
python -m http.server 5173           # para verlo en http://localhost:5173
```

El validador se ejecuta en cada Pull Request. Comprueba que las tablas cuadren y
sigan la notación, que no falte ningún dato y que nadie cuele código en una receta.
Lo que no comprueba son los alérgenos: eso lo mira una persona.

| Dónde | Qué hay |
| --- | --- |
| `recetas/` | Una receta por archivo |
| `plantilla/receta-plantilla.html` | El diseño de todas las recetas y el punto de partida para una nueva |
| `index.html` | El índice; la lista de recetas la escribe `construir.py` |
| `scripts/imagenes.py` | Dibuja el logo, los iconos y las vistas previas |
| `video/` | El código del vídeo de la cabecera: animación, música y voz |

## Lo siguiente

- **Que funcione sin cobertura** y se pueda instalar como una app.
- **Lista de la compra:** marcar varias recetas y sumar sus ingredientes.

## Licencia

[MIT](LICENSE)
