# Buscador de actas en PDF
Proyecto final de Desarrollo de Sistemas IV, Universidad de Sonora.

## Integrantes

- Sergio Alejandro Olivas Salazar
- Xavier Alejandro González Pacheco
- Luis Arian Urias Gallego

## Descripción del sistema

Aplicación local en Python que recopila actas en formato PDF publicadas en el sitio de la Facultad Interdisciplinaria de Ingeniería (`https://fi-ing.unison.mx/actas/`) y en otras URLs registradas por el usuario. Extrae el texto de cada documento, lo guarda en una DB SQLite y permite buscar coincidencias desde una interfaz web hecha con Flask, Bootstrap y la biblioteca `Levenshtein`.

## Instalación

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/NotAleFr/Buscador-de-Actas-FI-ING.git
cd Buscador-de-Actas-FI-ING

python -m venv .venv
.venv\Scripts\activate
# En Linux o macOS: source .venv/bin/activate

pip install -r requirements.txt
```

## Ejecución

Cada paso se puede ejecutar por separado o en un solo comando.

| Acción | Comando |
|---|---|
| Rastrear, descargar e indexar todo | `python main.py update` |
| Iniciar el buscador web | `python main.py web` (o `python app.py`) en `http://127.0.0.1:5000` |
| Solo rastrear y registrar PDFs | `python scraper.py crawl` |
| Descargar PDFs pendientes | `python scraper.py download` |
| Descargar solo N documentos | `python scraper.py download --limit 5` |
| Rastrear y descargar | `python scraper.py run` |
| Ver resumen de descargas | `python scraper.py status` |
| Indexar PDFs descargados | `python indexer.py` |
| Listar PDFs sin texto o con error | `python indexer.py --report` |
| Probar búsqueda desde consola | `python search.py "consejo divisional"` |
