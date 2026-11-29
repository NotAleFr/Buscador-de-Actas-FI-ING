import argparse
import os
import re

import pymupdf  # PyMuPDF

import config
import db
from textos import normalizar_texto

TAM, SOLAPE, MIN_CHARS = 700, 150, 50
# documents.indexed: 0 pendiente | 1 indexado | 2 sin texto extraible | 3 error al leer


def trocear(texto):
    """Fragmentos de ~700 caracteres con solape, cortando en espacios."""
    texto = re.sub(r"\s+", " ", texto).strip()
    piezas, i = [], 0
    while i < len(texto):
        fin = min(i + TAM, len(texto))
        if fin < len(texto):
            corte = texto.rfind(" ", i + TAM // 2, fin)
            if corte != -1:
                fin = corte
        pieza = texto[i:fin].strip()
        if pieza:
            piezas.append(pieza)
        if fin >= len(texto):
            break
        i = max(fin - SOLAPE, i + 1)
    return piezas


def indexar(conn):
    docs = conn.execute(
        "SELECT id, local_path, link_text FROM documents "
        "WHERE status='downloaded' AND indexed=0").fetchall()
    print(f"{len(docs)} documento(s) por indexar")
    for d in docs:
        try:
            with pymupdf.open(os.path.join(config.BASE_DIR, d["local_path"])) as pdf:
                paginas = [(n, p.get_text()) for n, p in enumerate(pdf, start=1)]
        except Exception as e:
            conn.execute("UPDATE documents SET indexed=3, error=? WHERE id=?", (str(e), d["id"]))
            conn.commit()
            print(f"  [ERROR] {d['link_text']}: {e}")
            continue

        total = sum(len(t.strip()) for _, t in paginas)
        if total < MIN_CHARS:
            conn.execute("UPDATE documents SET indexed=2, error='sin texto extraible (posible escaneo)' WHERE id=?", (d["id"],))
            conn.commit()
            print(f"  [SIN TEXTO] {d['link_text']}")
            continue

        conn.execute("DELETE FROM chunks WHERE document_id=?", (d["id"],))
        for n, texto in paginas:
            for k, pieza in enumerate(trocear(texto)):
                conn.execute(
                    "INSERT INTO chunks(document_id, page, chunk_no, text, text_norm) VALUES (?,?,?,?,?)",
                    (d["id"], n, k, pieza, normalizar_texto(pieza)))
        conn.execute("UPDATE documents SET indexed=1, error=NULL WHERE id=?", (d["id"],))
        conn.commit()
        print(f"  [OK] {d['link_text']} ({len(paginas)} pág.)")


def reporte(conn):
    for r in conn.execute("SELECT link_text, url, indexed, error FROM documents WHERE indexed IN (2,3)"):
        print(f"{r['link_text']} | {r['error']} | {r['url']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="listar PDFs sin texto o con error")
    args = ap.parse_args()
    conn = db.conectar()
    reporte(conn) if args.report else indexar(conn)