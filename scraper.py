import argparse
import os
import time
from collections import deque
from urllib.parse import parse_qs, unquote, urldefrag, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import config
import db


# - helpers
def NormalizeUrl(url):
    clean_url = url.split("#")[0]
    parsed = urlparse(clean_url)
    query = parse_qs(parsed.query)
    if "page_id" in query:
        page_id = query["page_id"][0]
        return parsed.scheme + "://" + parsed.netloc + "/?page_id=" + page_id
    return clean_url


def IsPdf(url):
    return urlparse(url).path.lower().endswith(".pdf")


def NewSession():
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    return session


# - crawl
def GetContentContainer(soup):
    for selector in config.CONTENT_SELECTORS:
        node = soup.select_one(selector)
        if node is not None:
            for extra in node.select("nav, footer"):
                extra.decompose()
            return node

    if soup.body is not None:
        for extra in soup.body.select("header, nav, footer, aside"):
            extra.decompose()
        return soup.body

    return None


def CrawlSource(seedUrl, session):
    normalizedSeed = NormalizeUrl(seedUrl)
    if IsPdf(normalizedSeed):
        return {normalizedSeed: ("", normalizedSeed)}, None

    baseDomain = urlparse(normalizedSeed).netloc
    queue = deque([(normalizedSeed, 0)])
    visited = set()
    foundPdfs = {}
    lastError = None

    while queue and len(visited) < config.MAX_PAGES:
        url, depth = queue.popleft()
        if url in visited:
            continue
        visited.add(url)

        time.sleep(config.REQUEST_DELAY)
        try:
            response = session.get(url, timeout=config.TIMEOUT)
            response.raise_for_status()
        except requests.RequestException as err:
            lastError = f"{url}: {err}"
            print(f"  [ERROR] {lastError}")
            continue

        contentType = response.headers.get("Content-Type", "").lower()
        finalUrl = NormalizeUrl(response.url)
        if "application/pdf" in contentType:
            foundPdfs[finalUrl] = ("", finalUrl)
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        container = GetContentContainer(soup)
        if container is None:
            lastError = f"{url}: sin contenedor de contenido"
            print(f"  [OMITIDA] {url}")
            continue

        print(f"  [{depth}] {url}")
        for anchor in container.find_all("a", href=True):
            href = NormalizeUrl(urljoin(finalUrl, anchor["href"]))
            if urlparse(href).scheme not in ("http", "https"):
                continue
            if any(blocked in href for blocked in config.EXCLUDED_PATHS):
                continue

            linkText = " ".join(anchor.get_text().split())
            if IsPdf(href):
                previous = foundPdfs.get(href)
                if previous is None or (linkText and not previous[0]):
                    foundPdfs[href] = (linkText, url)
            elif (
                urlparse(href).netloc == baseDomain
                and depth < config.MAX_DEPTH
                and href not in visited
            ):
                queue.append((href, depth + 1))

    return foundPdfs, lastError


def RegisterDocuments(conn, foundPdfs):
    newCount = 0
    for pdfUrl, (linkText, pageUrl) in foundPdfs.items():
        filename = os.path.basename(unquote(urlparse(pdfUrl).path))
        title = linkText if linkText else filename
        cursor = conn.execute(
            "INSERT OR IGNORE INTO documents(url, link_text, page_url) VALUES (?, ?, ?)",
            (pdfUrl, title, pageUrl),
        )
        newCount += cursor.rowcount
    conn.commit()
    return newCount


def CrawlAllSources(conn, session):
    totalNew = 0
    sources = conn.execute("SELECT id, url FROM sources ORDER BY id").fetchall()
    for source in sources:
        print(f"Rastreando {source['url']}")
        foundPdfs, lastError = CrawlSource(source["url"], session)
        conn.execute(
            "UPDATE sources SET last_error = ? WHERE id = ?",
            (lastError, source["id"]),
        )
        conn.commit()
        newCount = RegisterDocuments(conn, foundPdfs)
        totalNew += newCount
        print(f"  -> {len(foundPdfs)} PDFs encontrados, {newCount} nuevos")
    return totalNew


# ---------- cli ----------
def Main():
    parser = argparse.ArgumentParser(description="Recopilador de actas en PDF")
    subparsers = parser.add_subparsers(dest="cmd", required=True)

    addParser = subparsers.add_parser("add-url", help="agregar una URL fuente")
    addParser.add_argument("url")

    subparsers.add_parser("list-urls", help="mostrar URLs fuente")
    subparsers.add_parser("crawl", help="buscar PDFs y registrarlos")

    args = parser.parse_args()
    conn = db.Connect()
    session = NewSession()

    try:
        if args.cmd == "add-url":
            if urlparse(args.url).scheme not in ("http", "https"):
                raise SystemExit("La URL debe empezar con http:// o https://")
            cursor = conn.execute(
                "INSERT OR IGNORE INTO sources(url) VALUES (?)",
                (NormalizeUrl(args.url),),
            )
            conn.commit()
            print("URL agregada." if cursor.rowcount else "Esa URL ya estaba registrada.")
        elif args.cmd == "list-urls":
            for row in conn.execute("SELECT id, url, last_error FROM sources ORDER BY id"):
                suffix = f" [ERROR: {row['last_error']}]" if row["last_error"] else ""
                print(f"{row['id']} {row['url']}{suffix}")
        elif args.cmd == "crawl":
            CrawlAllSources(conn, session)
    finally:
        conn.close()


if __name__ == "__main__":
    Main()
