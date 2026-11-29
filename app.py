from urllib.parse import urlparse

from flask import Flask, flash, redirect, render_template, request, url_for

import db
import scraper
import search

app = Flask(__name__)
app.secret_key = "buscador-actas-local"
_cache = {"firma": None, "indice": None}

POR_PAGINA = 20


def paginar(items, pagina, por_pagina=POR_PAGINA):
    total_paginas = max(1, -(-len(items) // por_pagina))
    pagina = min(max(pagina, 1), total_paginas)
    ini = (pagina - 1) * por_pagina
    return items[ini:ini + por_pagina], pagina, total_paginas


def obtener_indice():
    conn = db.conectar()
    try:
        firma = tuple(conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM chunks").fetchone())
        if _cache["indice"] is None or firma != _cache["firma"]:
            _cache["indice"] = search.Indice(conn)
            _cache["firma"] = firma
        sin_texto = conn.execute("SELECT COUNT(*) FROM documents WHERE indexed IN (2, 3)").fetchone()[0]
        err_fuentes = conn.execute(
            "SELECT COUNT(*) FROM sources WHERE last_error IS NOT NULL AND last_error != ''"
        ).fetchone()[0]
        err_descargas = conn.execute("SELECT COUNT(*) FROM documents WHERE status = 'failed'").fetchone()[0]
    finally:
        conn.close()
    return _cache["indice"], sin_texto, err_fuentes + err_descargas


@app.route("/")
def inicio():
    indice, sin_texto, n_errores = obtener_indice()
    enviada = "q" in request.args
    q = request.args.get("q", "").strip()[:200]
    try:
        umbral = float(request.args.get("umbral", search.UMBRAL_DEFECTO))
    except ValueError:
        umbral = search.UMBRAL_DEFECTO
    umbral = min(max(umbral, 0.5), 1.0)
    try:
        pagina = int(request.args.get("pagina", 1))
    except ValueError:
        pagina = 1

    resultados, total, total_paginas = [], 0, 1
    if enviada and q:
        todos = search.buscar(indice, q, umbral)
        total = len(todos)
        resultados, pagina, total_paginas = paginar(todos, pagina)
    else:
        pagina = 1
    primero = (pagina - 1) * POR_PAGINA + 1

    return render_template(
        "index.html",
        q=q,
        enviada=enviada,
        umbral=umbral,
        resultados=resultados,
        total=total,
        pagina=pagina,
        total_paginas=total_paginas,
        primero=primero,
        ultimo=primero + len(resultados) - 1,
        indice=indice,
        sin_texto=sin_texto,
        n_errores=n_errores,
    )


@app.route("/estado")
def estado():
    conn = db.conectar()
    try:
        fuentes = conn.execute("SELECT id, url, last_error FROM sources ORDER BY id").fetchall()
        descargas = conn.execute("SELECT status, COUNT(*) AS n FROM documents GROUP BY status").fetchall()
        n_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        n_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        n_indexados = conn.execute("SELECT COUNT(*) FROM documents WHERE indexed = 1").fetchone()[0]
        sin_texto = conn.execute(
            "SELECT link_text, url, error FROM documents WHERE indexed IN (2, 3) ORDER BY link_text"
        ).fetchall()
        fallidos = conn.execute(
            "SELECT link_text, url, error FROM documents WHERE status = 'failed' ORDER BY link_text"
        ).fetchall()
    finally:
        conn.close()
    return render_template(
        "estado.html",
        fuentes=fuentes,
        descargas=descargas,
        n_docs=n_docs,
        n_chunks=n_chunks,
        n_indexados=n_indexados,
        sin_texto=sin_texto,
        fallidos=fallidos,
    )


@app.route("/fuentes", methods=["POST"])
def agregar_fuente():
    raw_url = request.form.get("url", "").strip()
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        flash("Ingresa una URL válida que empiece con http:// o https://.", "danger")
        return redirect(url_for("estado"))

    clean_url = scraper.NormalizeUrl(raw_url)
    conn = db.conectar()
    try:
        cur = conn.execute("INSERT OR IGNORE INTO sources(url) VALUES (?)", (clean_url,))
        conn.commit()
        if cur.rowcount:
            flash("URL agregada. Ejecuta la actualización para rastrear e indexar sus actas.", "success")
        else:
            flash("Esa URL ya estaba registrada.", "warning")
    finally:
        conn.close()
    return redirect(url_for("estado"))


if __name__ == "__main__":
    app.run(debug=False)
