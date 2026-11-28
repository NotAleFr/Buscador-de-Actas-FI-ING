"""Busqueda aproximada sobre los fragmentos indexados, con Levenshtein."""
import re
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache

from Levenshtein import ratio

from textos import normalizar_texto

# Palabra = letras/digitos (sin "_"), incluyendo marcas combinantes (acentos descompuestos)
TOKEN_RE = re.compile(r"(?:[^\W_]|[\u0300-\u036f])+")

UMBRAL_DEFECTO = 0.75   # similitud minima para mostrar un resultado
UMBRAL_CORTAS = 0.90    # consultas de <= LARGO_CORTO caracteres: casi exactas
LARGO_CORTO = 5
UMBRAL_PALABRA = 0.70   # similitud minima palabra-a-palabra para preseleccionar
CONTEXTO = 25           # palabras de contexto a cada lado de la coincidencia
MAX_RESULTADOS = 50     # actas mostradas como maximo


@lru_cache(maxsize=300_000)
def _partes(token):
    return tuple(normalizar_texto(token).split())


def tokenizar(texto):
    """[(palabra_normalizada, inicio, fin)] con posiciones sobre el texto ORIGINAL."""
    salida = []
    for m in TOKEN_RE.finditer(texto):
        for parte in _partes(m.group()):
            salida.append((parte, m.start(), m.end()))
    return salida


def _es_numero(palabra):
    return any(c.isdigit() for c in palabra)


def clave_natural(texto):
    """Clave de orden "natural": ACTA 2 < ACTA 99 < ACTA 100 < ACTA 100-1.
    Los grupos de digitos se comparan como numeros y el resto como texto."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", texto)]


class Indice:
    """Carga los fragmentos de SQLite a memoria (la busqueda no toca la web)."""

    def __init__(self, conn):
        self.chunks = []
        self.invertido = defaultdict(set)      # palabra -> posiciones en self.chunks
        filas = conn.execute(
            "SELECT c.document_id, c.page, c.text, d.link_text, d.url "
            "FROM chunks c JOIN documents d ON d.id = c.document_id "
            "WHERE d.indexed = 1")
        for f in filas:
            toks = tokenizar(f["text"])
            if not toks:
                continue
            palabras = [t[0] for t in toks]
            offs, pos = [], 0
            for p in palabras:
                offs.append(pos)
                pos += len(p) + 1
            i = len(self.chunks)
            self.chunks.append({
                "doc_id": f["document_id"], "pagina": f["page"], "texto": f["text"],
                "titulo": f["link_text"], "url": f["url"],
                "palabras": palabras, "norm": " ".join(palabras), "offs": offs,
                "ini": [t[1] for t in toks], "fin": [t[2] for t in toks],
            })
            for p in set(palabras):
                self.invertido[p].add(i)
        self.vocabulario = list(self.invertido)
        self.n_documentos = len({c["doc_id"] for c in self.chunks})

    def preseleccionar(self, qpal):
        """Toma la palabra mas rara de la consulta (con variantes parecidas) y
        devuelve (variantes, ids de fragmentos que las contienen).
        Los numeros se buscan exactos; el resto, con tolerancia."""
        mejor = None
        for qw in set(qpal):
            if _es_numero(qw):
                sim = {qw} if qw in self.invertido else set()
            else:
                sim = {w for w in self.vocabulario if ratio(qw, w) >= UMBRAL_PALABRA}
            if not sim:
                if _es_numero(qw):
                    return None          # un numero exigido que no existe: sin resultados
                continue
            ids = set().union(*(self.invertido[w] for w in sim))
            if mejor is None or len(ids) < len(mejor[1]):
                mejor = (sim, ids)
        return mejor


def _mejor_ventana(ch, q, n, sim, nums):
    """(similitud, palabra_inicio, palabra_fin) de la mejor coincidencia en un fragmento."""
    palabras = ch["palabras"]
    L = len(palabras)

    # 1) coincidencia exacta de la frase, respetando limites de palabra
    pos = (" " + ch["norm"] + " ").find(" " + q + " ")
    if pos != -1:
        ini = bisect_right(ch["offs"], pos) - 1
        return 1.0, ini, min(ini + n, L)

    # 2) ventanas deslizantes de n-1, n y n+1 palabras alrededor de las palabras parecidas
    tams = sorted({min(L, max(1, t)) for t in ((n,) if n == 1 else (n - 1, n, n + 1))})
    inicios = set()
    for h, w in enumerate(palabras):
        if w in sim:
            for t in tams:
                for i in range(max(0, h - t + 1), min(h, L - t) + 1):
                    inicios.add((i, t))
    mejor = (0.0, 0, 0)
    for i, t in inicios:
        ventana = palabras[i:i + t]
        if nums and not nums <= set(ventana):      # los numeros deben coincidir exactos
            continue
        s = ratio(q, " ".join(ventana))
        if s > mejor[0]:
            mejor = (s, i, i + t)
    return mejor


def _armar(ch, score, a, b):
    L = len(ch["palabras"])
    desde, hasta = max(0, a - CONTEXTO), min(L, b + CONTEXTO)
    ini_m, fin_m = ch["ini"][a], ch["fin"][b - 1]
    texto = ch["texto"]
    return {
        "doc_id": ch["doc_id"],
        "titulo": ch["titulo"], "url": ch["url"], "pagina": ch["pagina"],
        "score": score, "porcentaje": int(score * 100),
        "antes": texto[ch["ini"][desde]:ini_m],
        "coincidencia": texto[ini_m:fin_m],
        "despues": texto[fin_m:ch["fin"][hasta - 1]],
        "puntos_ini": desde > 0, "puntos_fin": hasta < L,
    }


def buscar(indice, consulta, umbral=UMBRAL_DEFECTO):
    """Devuelve una lista de actas ordenadas por similitud (mayor a menor).
    Cada elemento trae su mejor coincidencia y, en "otras", las demas paginas."""
    q = normalizar_texto(consulta)
    if not q:
        return []
    if len(q) <= LARGO_CORTO:
        umbral = max(umbral, UMBRAL_CORTAS)
    qpal = q.split()
    n = len(qpal)
    nums = {w for w in qpal if _es_numero(w)}

    pre = indice.preseleccionar(qpal)
    if pre is None:
        return []
    sim, ids = pre

    mejores = {}                                  # un resultado por (documento, pagina)
    for i in ids:
        ch = indice.chunks[i]
        score, a, b = _mejor_ventana(ch, q, n, sim, nums)
        if score < umbral:
            continue
        clave = (ch["doc_id"], ch["pagina"])
        if clave in mejores and mejores[clave]["score"] >= score:
            continue
        mejores[clave] = _armar(ch, score, a, b)

    por_doc = {}
    for r in mejores.values():
        por_doc.setdefault(r["doc_id"], []).append(r)

    grupos = []
    for rs in por_doc.values():
        rs.sort(key=lambda r: (-r["score"], r["pagina"]))
        principal = dict(rs[0])
        principal["otras"] = sorted(rs[1:], key=lambda r: r["pagina"])
        grupos.append(principal)
    return sorted(grupos, key=lambda r: (-r["score"], clave_natural(r["titulo"]), r["doc_id"]))


if __name__ == "__main__":
    import sys

    import db

    consulta = " ".join(sys.argv[1:])
    if not consulta.strip():
        print("Escribe una consulta: python search.py \"consejo divisional\"")
    else:
        resultados = buscar(Indice(db.conectar()), consulta)
        if not resultados:
            print("Sin coincidencias.")
        for r in resultados[:5]:
            print(f"{r['porcentaje']:3d}%  {r['titulo']}  (pag. {r['pagina']})")
