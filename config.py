import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PDF_DIR = os.path.join(DATA_DIR, "pdfs")
DB_PATH = os.path.join(DATA_DIR, "actas.db")

USER_AGENT = "BuscadorActas/1.0"
TIMEOUT = 20
REQUEST_DELAY = 0.3
MAX_DEPTH = 3
MAX_PAGES = 80
CONTENT_SELECTORS = [".post-content", "#primary"]
EXCLUDED_PATHS = ["wp-login", "wp-admin"]

INITIAL_SOURCES = ["https://fi-ing.unison.mx/actas/"]
