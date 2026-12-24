# Cómo añadir una receta

Se aceptan recetas de fuera, y con ganas. Entran por **Pull Request** y las reviso yo
([@AIAYN-creator](https://github.com/AIAYN-creator)) antes de publicarlas.

**¿No sabes HTML?** Abre un
[issue con la plantilla "Proponer una receta"](https://github.com/AIAYN-creator/Recetas-/issues/new/choose),
escribe ingredientes y pasos en texto normal, y ya la montamos.

## Qué recetas encajan

- Las que **has cocinado tú**, más de una vez, y te salen bien.
- Con cantidades y tiempos concretos, no "un poco de" ni "hasta que esté".
- Las tradicionales, **sin atajos ni versiones libres**. Si es una variante, que se
  note en el título.

## Para quién se escribe

Para alguien de ciencias que **no ha cocinado nunca**: sigue un procedimiento al pie de la
letra, pero no sabe lo que en una cocina se da por sabido. Si un paso le obliga a
adivinar, está a medias. Cada acción tiene que contestar a tres preguntas:

| Pregunta | A medias | Bien |
| --- | --- | --- |
| **¿Cómo y con qué?** | fundir | fundir en un cazo a fuego suave, removiendo |
| **¿Cuánto?** | tapar y enfriar | tapar con film transparente y enfriar mínimo 2h |
| **¿Hasta cuándo?** | pochar | pochar 8–10 min, hasta que esté blanda y transparente |

El tiempo orienta, pero manda la señal: cada cocina calienta distinto. Y tres despistes
que se cuelan siempre:

- **Todo lo que se usa está en la lista**, también la sal en gramos y el limón de servir.
- **El orden es el real**: primero se corta, luego se seca y se sala. La sal de un arroz se
  prueba en el caldo, antes de echar el arroz.
- **Los minutos de la ficha suman** lo que suman los pasos, contando las tandas.

Los fuegos (*suave*, *medio*, *fuerte*) y palabras como *pochar* o *laminar* ya se explican
en la guía que lleva cada receta al final. Usa esas, y si necesitas otra, explícala.

## El proceso

```bash
git checkout -b receta/fideua-de-marisco
cp plantilla/receta-plantilla.html recetas/fideua-de-marisco.html

# ...rellena los cuatro bloques del archivo...

python scripts/construir.py          # monta la página y la añade al índice
python scripts/validar_recetas.py    # tiene que decir "Todo correcto"

git add recetas/ index.html assets/social/
git commit -m "Añadir fideuá de marisco"
```

El nombre del archivo, en minúsculas, con guiones y sin acentos ni eñes. Una receta
por Pull Request.

Solo hace falta Python 3. Para dibujar la vista previa se necesitan además Pillow y las
fuentes de Windows; si no los tienes, la receta usa la imagen general y ya la genero yo.

**Solo se editan los bloques DATOS, TITULO, TABLA y NOTAS.** Todo lo demás lo reescribe
`construir.py` desde la plantilla.

## 1. DATOS

```html
<meta name="receta:tiempo" content="50">
<meta name="receta:preparacion" content="Fumet de pescado hecho con antelación">
<!-- pescado: el fumet -->
<meta name="receta:alergenos" content="gluten, crustaceos, moluscos, pescado">
<meta name="receta:dieta" content="ninguna">
```

| Dato | Qué poner |
| --- | --- |
| `tiempo` | Minutos **activos**, los que pasas en la cocina. Los mismos que dice el subtítulo. |
| `preparacion` | Lo que hay que hacer con antelación, o `no`. |
| `alergenos` | Identificadores separados por comas, o `ninguno`. Deja un comentario cuando no sea obvio de dónde sale. |
| `aviso-alergenos` | Opcional. Cuando depende de la marca o de un acompañamiento: *"Elige un chocolate negro sin frutos secos"*. Sale en rojo en la receta y en el índice. |
| `dieta` | `vegana`, `vegetariana` (admite huevo y lácteos) o `ninguna`. |
| `raciones` | Opcional, si no es para 4 comensales: para cuántas unidades son las cantidades, por ejemplo `68`. |
| `raciones-nombre` | Opcional. Cómo se llaman: `Galletas (aprox.)`. |
| `raciones-salto` | Opcional. De cuántas en cuántas suman los botones. |

Los alérgenos son los 14 de la normativa europea: `gluten` · `crustaceos` · `huevo` ·
`pescado` · `cacahuete` · `soja` · `lacteos` · `frutos_cascara` · `apio` · `mostaza` ·
`sesamo` · `sulfitos` · `altramuces` · `moluscos`

Sé generoso declarándolos. Los que más se cuelan: el vino lleva `sulfitos`; morcillas y
embutidos suelen llevar pan rallado (`gluten`); la salsa Worcestershire lleva anchoa
(`pescado`); el alioli suele llevar `huevo`.

## 2. TABLA

Es la notación de [Cooking for Engineers](https://www.cookingforengineers.com/), y es
**lo único que no se negocia**: es la gracia del recetario.

La regla es una: **cada acción abarca, con `rowspan`, todo lo que lleva dentro**, tanto
los ingredientes que entran ahora como la mezcla que ya venía de antes. Las acciones se
van anidando hacia la derecha hasta la última, que lo abraza todo.

```
┌──────────────┬─────────┬─────────┬───────────────┬────────┐
│ 300 g carne  │ trocear │ sofreír │ añadir el     │        │
├──────────────┼─────────┤ 5 min   │ caldo y cocer │        │
│ 2 ajos       │ laminar │         │ 10 min        │ servir │
├──────────────┼─────────┴─────────┘               │        │
│ 150 ml caldo │                                   │        │
└──────────────┴───────────────────────────────────┴────────┘
```

| Clase | Para qué |
| --- | --- |
| `td.full` | Fila entera, **solo arriba**: algo sin ingrediente, como precalentar el horno. |
| `td.ing` | El ingrediente y su cantidad. Siempre en la primera columna. |
| `td.prep` | Preparación en frío: picar, pelar, reposar. |
| `td.cook` | Lo que se cocina o se mezcla. |
| `td.final` | El último paso. Abarca todos los ingredientes. |
| `td.gap` | Hueco: el ingrediente espera a la acción que tiene a su derecha. Un solo hueco con `colspan` y `rowspan`, no muchos sueltos. |

Tres consejos:

- **Ordena los ingredientes por cuándo entran.** Los que van juntos, en filas seguidas.
- **Lo que se reserva es una rama aparte.** Se queda esperando hasta la acción que lo
  devuelve a la olla.
- **Preciso, pero breve**: en infinitivo, en minúscula y sin pasar de unas 25 palabras. El
  porqué y los trucos van en las notas.

`data-step` numera los pasos que ilumina el botón *Siguiente*, de 1 a N sin saltos. Varias
celdas pueden compartir número si se hacen a la vez. Si algo descuadra, el validador dice
qué fila es.

### Cantidades

```html
<td class="ing"><span class="qty" data-base="400" data-unit="g">400</span> g de arroz bomba</td>
```

`data-base` es la cantidad **para 4 comensales** (o para las `raciones` que hayas
declarado). Para lo que se cuenta, como huevos o dientes de ajo, añade
`data-decimals="0"`. Lo que no se escala, como "sal al gusto", va sin `span`.

## 3. NOTAS

Lo que **no es un paso**. Empieza por *Qué necesitas*, con los cacharros, y sigue con lo que
ayude: cómo reconocer el punto, qué hacer si sale mal, conservación. Si no tienes, borra la
`<section>`, pero deja los comentarios del bloque.

## Qué miro al revisar

1. **Que la receta sea correcta.** Si es tradicional, que respete la tradición.
2. **Los alérgenos y la dieta.** Aquí soy tiquismiquis: hay gente que se fía de esa
   etiqueta, y el validador no puede comprobar si es verdad.
3. **Que la tabla cuente bien la receta**, con cada acción abrazando lo que de verdad usa.
4. **Que los tiempos y temperaturas sean concretos.**

Es posible que te pida cambios; casi todas los llevan. Gracias por cocinar.
