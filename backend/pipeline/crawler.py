import json
import os
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

_JUNK_URL_PATTERNS = {
    "/tag/", "/category/", "/author/", "/page/", "/feed", "/rss",
    "?s=", "?search=", "?q=", "/login", "/signup", "/register",
    "/cart", "/checkout", "/wp-admin", "/wp-login", "/.well-known",
    "/cdn-cgi/", "/search?",
}

_JUNK_TITLES = {"404", "not found", "page not found", "login", "sign in", "sign up", "403", "access denied"}


def _clean_url(url: str) -> str:
    return url.split("#")[0].rstrip("/")


def _is_junk_url(url: str) -> bool:
    lower = url.lower()
    return any(p in lower for p in _JUNK_URL_PATTERNS)


def _is_junk_page(content: str, title: str, soup: BeautifulSoup) -> bool:
    if title.lower().strip() in _JUNK_TITLES:
        return True
    # Nav-heavy pages: too many links relative to content words
    link_count = len(soup.find_all("a", href=True))
    word_count = len(content.split())
    if word_count > 0 and link_count / word_count > 0.15 and link_count > 30:
        return True
    return False


def _parse_sitemap(sitemap_url: str, seed_domains: set[str], emit) -> list[str]:
    try:
        resp = requests.get(sitemap_url, timeout=10)
        if resp.status_code != 200:
            return []
        root = ElementTree.fromstring(resp.content)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = []
        # Sitemap index — recurse into sub-sitemaps
        for sitemap in root.findall("sm:sitemap/sm:loc", ns):
            sub_urls = _parse_sitemap(sitemap.text.strip(), seed_domains, emit)
            urls.extend(sub_urls)
        # Regular sitemap
        for loc in root.findall("sm:url/sm:loc", ns):
            url = _clean_url(loc.text.strip())
            if urlparse(url).netloc in seed_domains:
                urls.append(url)
        return urls
    except Exception:
        return []


def crawl(urls: list[str], topic: str, max_pages: int, emit) -> list[dict]:
    seed_domains = {urlparse(u).netloc for u in urls}
    visited: set[str] = set()
    found: list[dict] = []
    os.makedirs(DATA_DIR, exist_ok=True)

    emit(f"[crawl] Starting — {len(urls)} seed URL(s), max {max_pages} pages")

    # Try sitemaps first for smarter URL discovery
    sitemap_urls: list[str] = []
    for seed in urls:
        parsed = urlparse(seed)
        base = f"{parsed.scheme}://{parsed.netloc}"
        for path in ("/sitemap.xml", "/sitemap_index.xml"):
            discovered = _parse_sitemap(base + path, seed_domains, emit)
            if discovered:
                emit(f"[crawl] Sitemap found at {base + path} — {len(discovered)} URLs")
                sitemap_urls.extend(discovered)
                break

    # Seed queue: sitemap URLs first, then original seeds, filtered for junk
    to_visit: list[str] = []
    seen_queue: set[str] = set()

    def enqueue(u: str):
        u = _clean_url(u)
        if u not in seen_queue and not _is_junk_url(u):
            seen_queue.add(u)
            to_visit.append(u)

    for u in (sitemap_urls or urls):
        enqueue(u)
    for u in urls:
        enqueue(u)

    while to_visit and len(visited) < max_pages:
        url = to_visit.pop(0)
        if url in visited:
            continue

        domain = urlparse(url).netloc
        if domain not in seed_domains:
            continue

        visited.add(url)

        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code != 200:
                continue

            soup = BeautifulSoup(resp.content, "lxml")

            title_tag = soup.find("title")
            title = title_tag.get_text().strip() if title_tag else url.split("/")[-1]

            main = soup.find("main") or soup.find("article") or soup.find("body")
            for tag in main.find_all(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()

            content = main.get_text(separator="\n", strip=True)
            code_blocks = [c.get_text() for c in soup.find_all("code")]

            if len(content) < 200:
                continue

            if _is_junk_page(content, title, soup):
                continue

            doc = {
                "url": url,
                "title": title,
                "content": content,
                "code_snippets": code_blocks,
                "scraped_at": datetime.now().isoformat(),
                "content_length": len(content),
            }
            found.append(doc)
            emit(f"[crawl] ({len(found)}) {title[:60]}")

            # Only discover more links if we didn't have a sitemap
            if not sitemap_urls:
                for link in soup.find_all("a", href=True):
                    abs_url = _clean_url(urljoin(url, link["href"]))
                    ext = abs_url.split("?")[0].split(".")[-1].lower()
                    if ext in {"pdf", "zip", "png", "jpg", "gif", "svg"}:
                        continue
                    enqueue(abs_url)

            time.sleep(0.3)

        except Exception as e:
            emit(f"[crawl] skip {url} — {str(e)[:50]}")
            continue

    pages_path = os.path.join(DATA_DIR, "crawled_pages.json")
    with open(pages_path, "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, indent=2)

    emit(f"[crawl] Done — {len(found)} pages stored")
    return found
