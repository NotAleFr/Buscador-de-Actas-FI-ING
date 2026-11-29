"""Punto de entrada unico para actualizar el indice o iniciar la web."""
import argparse

import db
import indexer
import scraper


def actualizar():
    conn = db.conectar()
    try:
        sesion = scraper.NewSession()

        print("== 1/3 Rastreo de URLs fuente ==")
        nuevos = scraper.CrawlAllSources(conn, sesion)

        print("\n== 2/3 Descarga de PDFs pendientes ==")
        ok, fallos = scraper.DownloadPending(conn, sesion)

        print("\n== 3/3 Indexacion ==")
        indexer.indexar(conn)

        print("\n== Resumen ==")
        print(f"PDFs nuevos registrados: {nuevos}")
        print(f"Descargados ahora: {ok} | Fallidos: {fallos}")
        for r in conn.execute("SELECT status, COUNT(*) AS n FROM documents GROUP BY status"):
            print(f"  descarga {r['status']}: {r['n']}")
        etiquetas = {0: "pendientes", 1: "indexados", 2: "sin texto extraible", 3: "con error de lectura"}
        for r in conn.execute(
            "SELECT indexed, COUNT(*) AS n FROM documents WHERE status = 'downloaded' GROUP BY indexed"
        ):
            print(f"  indexacion {etiquetas.get(r['indexed'], r['indexed'])}: {r['n']}")
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description="Sistema de actas en PDF")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("update", help="rastrear, descargar e indexar")
    sub.add_parser("web", help="iniciar el buscador web")
    args = ap.parse_args()

    if args.cmd == "update":
        actualizar()
    elif args.cmd == "web":
        from app import app
        app.run(debug=False)


if __name__ == "__main__":
    main()
