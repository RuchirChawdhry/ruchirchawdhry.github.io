"""Notify IndexNow of changed root pages and newly discovered project URLs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import xml.etree.ElementTree as ET

HOST = "ruchirchawdhry.github.io"
ORIGIN = f"https://{HOST}"
ROOT_PAGES = (ORIGIN + "/", ORIGIN + "/feeds/")
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
LIMIT = 10_000


def fetch(url):
    request = Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "Portfolio-IndexNow/1.0"})
    with urlopen(request, timeout=25) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError(f"Unexpected response for {url}")
        return response.read(52_428_801)


def same_host(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc == HOST and not p.fragment and not p.query


def sitemap_urls(raw):
    if len(raw) > 52_428_800 or b"<!DOCTYPE" in raw.upper():
        raise ValueError("Invalid sitemap")
    root = ET.fromstring(raw)
    if root.tag != NS + "urlset":
        raise ValueError("Expected a URL sitemap")
    return {u for e in root.findall(NS + "url")
            if (u := e.findtext(NS + "loc", "").strip()) and same_host(u)}


def changes(previous, hashes, discovered):
    # Do not retrospectively submit the whole existing sitemap on first run.
    # Keep previously discovered URLs to avoid re-submission on transient sitemap failures.
    changed = {url for url, digest in hashes.items()
               if previous.get("hashes", {}).get(url) != digest}
    seen = set(previous.get("seen", []))
    if previous:
        changed.update(discovered - seen)
    return sorted(changed), {"hashes": hashes, "seen": sorted(seen | discovered)}


def submit(key, urls):
    for start in range(0, len(urls), LIMIT):
        body = json.dumps({"host": HOST, "key": key, "keyLocation": f"{ORIGIN}/{key}.txt",
                           "urlList": urls[start:start + LIMIT]}).encode("utf-8")
        req = Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        with urlopen(req, timeout=30) as response:
            if response.status not in (200, 202):
                raise RuntimeError(f"IndexNow returned HTTP {response.status}")
            print(f"IndexNow HTTP {response.status}: {len(urls[start:start + LIMIT])} URLs received")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    key = args.key_file.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9a-f]{32}", key) or args.key_file.name != f"{key}.txt":
        raise ValueError("Invalid ownership key file")
    for attempt in range(6):
        try:
            if fetch(f"{ORIGIN}/{key}.txt").decode("utf-8").strip() == key:
                break
        except (HTTPError, ValueError):
            pass
        if attempt == 5:
            raise RuntimeError("Live ownership key unavailable after deployment")
        time.sleep(10)
    previous = json.loads(args.state.read_text(encoding="utf-8")) if args.state.exists() else {}
    hashes = {url: hashlib.sha256(fetch(url)).hexdigest() for url in ROOT_PAGES}
    discovered = sitemap_urls(fetch(ORIGIN + "/sitemap.xml"))
    urls, state = changes(previous, hashes, discovered)
    print(f"{len(urls)} changed/new URLs; {len(discovered)} currently discovered sitemap URLs")
    if args.dry_run:
        return
    if urls:
        submit(key, urls)
    else:
        print("No changes; skipped IndexNow submission")
    args.state.parent.mkdir(parents=True, exist_ok=True)
    args.state.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
