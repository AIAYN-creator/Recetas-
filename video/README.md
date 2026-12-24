# El vídeo de la cabecera

Aquí está todo lo que hace falta para volver a hacerlo o cambiarlo. No hay editor de
vídeo: es una página web que sabe cómo tiene que estar en cada instante, y un script que
la fotografía.

| Archivo | Qué es |
| --- | --- |
| `teaser.html` | La animación, con los tiempos arriba del todo |
| `movimiento.js` | Las cuentas: curvas, muelle y cámara |
| `sonido.py` | La música y los efectos, sintetizados desde cero, y la mezcla con la voz |
| `guion.txt`, `voz/` | Lo que dice el narrador y las tomas elegidas |
| `voz.py` | Graba tomas nuevas del guion |
| `render.py` | Lo junta todo en `assets/` |

## Verlo

Con `python -m http.server 5173` en la raíz de la repo:

- http://localhost:5173/video/teaser.html?play, la versión narrada (aquí, sin sonido)
- http://localhost:5173/video/teaser.html?play&corto, la corta
- http://localhost:5173/video/teaser.html?t=6.4, un instante concreto

## Generarlo

Hacen falta [ffmpeg](https://ffmpeg.org/), conexión para las tipografías y esto:

```bash
pip install playwright numpy scipy pillow
playwright install chromium

python video/render.py            # assets/teaser.mp4, narrado: unos 3 minutos
python video/render.py --corto    # assets/teaser.webp, mudo y en bucle
```

## Cambiarlo

- **La receta.** La tabla sale de `recetas/carbonara-italiana.html`. Si cambian sus
  celdas, hay que retocar el párrafo del principio (`TEXTO`, en `teaser.html`), que las
  cita por su número. Si se olvida alguna, la página da un error que dice cuál.
- **Los tiempos** están en `teaser.html` y en `sonido.py`. Tienen que coincidir.
- **La voz.** Se cambia `guion.txt` y se graban tomas con `voz.py`.

## Licencia

Todo es [MIT](../LICENSE), como el resto de la repo. La voz es
[davefx](https://huggingface.co/rhasspy/piper-voices/tree/main/es/es_ES/davefx/medium), de
Piper, publicada como dominio público (CC0).
