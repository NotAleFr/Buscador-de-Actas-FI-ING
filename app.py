from flask import Flask, render_template, request

import db
import search

app = Flask(__name__)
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
    finally:
        conn.close()
    return _cache["indice"], sin_texto


@app.route("/")
def inicio():
    indice, sin_texto = obtener_indice()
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
    )


if __name__ == "__main__":
    app.run(debug=False)
