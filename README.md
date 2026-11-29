# Buscador de actas en PDF
Proyecto final de Desarrollo de Sistemas IV, Universidad de Sonora.

## Integrantes

- Sergio Alejandro Olivas Salazar
- Xavier Alejandro González Pacheco
- Luis Arian Urias Gallego

## Descripción del sistema

App local en Python que rastrea las actas en PDF de la Facultad Interdisciplinaria de Ingeniería (`https://fi-ing.unison.mx/actas/`) y de otras URLs que agregue el usuario. Guarda los archivos y su texto en una DB SQLite y permite buscar coincidencias exactas o aproximadas desde una web en Flask con Bootstrap y `Levenshtein`.

Con la fuente inicial registra 455 PDFs: 399 indexados (14,756 fragmentos) y 56 escaneos sin texto extraíble.

Archivos principales:
- `config.py`: rutas, pausas, límites de rastreo y fuente inicial.
- `db.py`: esquema SQLite (`sources`, `documents`, `chunks`) y conexión.
- `scraper.py`: rastreo de enlaces y descarga de PDFs sin duplicados.
- `textos.py`: normalización de texto para indexado y búsqueda.
- `indexer.py`: extracción de texto con PyMuPDF y fragmentos por página.
- `search.py`: índice en memoria y búsqueda aproximada con `Levenshtein`.
- `app.py` y `templates/`: buscador web (`/`), estado y alta de URLs (`/estado`, `/fuentes`) y actualización desde la web (`/actualizar`).
- `main.py`: comandos `update` y `web`.

## Instalación

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/NotAleFr/Buscador-de-Actas-FI-ING.git
cd Buscador-de-Actas-FI-ING

python -m venv .venv
.venv\Scripts\activate
# Linux / macOS: source .venv/bin/activate

pip install -r requirements.txt
```

## Ejecución

| Acción | Comando |
|---|---|
| Iniciar la web | `python main.py web` (abre `http://127.0.0.1:5000`) |
| Rastrear, descargar e indexar todo | `python main.py update` |
| Solo rastrear | `python scraper.py crawl` |
| Descargar pendientes (o solo N) | `python scraper.py download` / `python scraper.py download --limit 5` |
| Rastrear y descargar | `python scraper.py run` |
| Ver estado de descargas | `python scraper.py status` |
| Indexar PDFs | `python indexer.py` |
| Ver PDFs sin texto o con error | `python indexer.py --report` |
| Buscar desde consola | `python search.py "consejo divisional"` |

También puedes actualizar todo desde el botón **Actualizar actas** en `/` o en `/estado` (la primera vez tarda varios minutos). Las búsquedas en `/` siempre consultan la DB local sin volver a hacer scraping, y los datos se mantienen al reiniciar la app.

## Cómo agregar nuevas URLs

Sin tocar el código:
- **En la web:** entra a `/estado`, escribe la URL en **Agregar nueva URL fuente**, dale a **Agregar URL** y luego **Actualizar actas**.
- **En consola:** `python scraper.py add-url <URL>` y luego `python main.py update`.

Las URLs quedan guardadas en `sources`. Si una URL falla o no responde, se registra el error en `sources.last_error` (visible en `/estado`) y el resto de fuentes sigue normal.

## Almacenamiento y control de archivos

- **PDFs:** se guardan en `data/pdfs/` con formato `<nombre>_<hash8>.pdf` para que archivos con el mismo nombre no se sobrescriban.
- **SQLite (`data/actas.db`):**
  - `sources`: URLs fuente y `last_error`.
  - `documents`: URL única del PDF, texto del enlace, página de origen, ruta local, SHA-256, estado de descarga (`pending`, `downloaded`, `failed`), error y estado de indexación (`0` pendiente, `1` indexado, `2` sin texto, `3` error).
  - `chunks`: fragmentos de ~700 caracteres (solape de 150) por documento y página, con texto original (`text`) y normalizado (`text_norm`).
- **Sin duplicados y recuperación:** la URL es única en `documents`. Antes de descargar se revisa que cada archivo siga en disco. Si se borró, se vuelve a descargar y reindexar en el mismo registro.
- **Descargas seguras:** se escribe en `.part`, se revisa `%PDF-` en los primeros bytes y luego se renombra.
- **Límites del rastreador:** usa `visited` (sin `#`), `MAX_DEPTH = 3`, `MAX_PAGES = 80`, pausa entre requests (`REQUEST_DELAY`), mismo dominio y exclusión de `wp-login`/`wp-admin`. Busca en `.post-content`/`#primary` y, si no es WordPress, usa `<body>` sin `header`, `nav`, `footer` ni `aside`.

## Similitud y ordenamiento

- Consulta y textos se normalizan igual con `textos.normalizar_texto` (minúsculas, sin acentos ni signos).
- Se preseleccionan fragmentos usando la palabra menos frecuente de la consulta (`Levenshtein.ratio >= 0.70`), y los números se buscan exactos.
- Coincidencia exacta de la frase = `1.0`. Si no, se calcula `Levenshtein.ratio` sobre ventanas de `n-1`, `n` y `n+1` palabras.
- Umbral por defecto `0.75` (configurable a `0.90` estricta o `0.60` flexible, y consultas de <= 5 caracteres usan `0.90`).
- Se ordena de mayor a menor similitud (empates por título en orden natural, ej. `ACTA 99` antes que `ACTA 100`), agrupando otras páginas del mismo documento en un desplegable y paginando de 20 en 20.

## Limitaciones y extras

**Limitaciones:**
- Los PDFs escaneados sin capa de texto (56 de 455) no se pueden buscar porque no hay OCR. Se reportan en `/estado` y con `indexer.py --report`.
- `Levenshtein` compara parecido entre palabras, no sinónimos ni significado.
- La primera descarga tarda varios minutos por las pausas entre solicitudes, y el rastreador solo puede leer páginas públicas (no páginas que pidan inicio de sesión).

**Extras:**
- Diseño con Bootstrap 5 adaptable a móviles, selector de umbral, agrupación por acta y paginación.
- Página `/estado` con resumen, errores de fuentes/descargas, alta de URLs desde el navegador y botón **Actualizar actas** en segundo plano.
