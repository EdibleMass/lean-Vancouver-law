#!/usr/bin/env python3
"""Polite, cached fetcher for the sources named in SOURCES.md.

Usage:
  python3 tools/fetch.py charter            # BC Laws CiviX: the Vancouver Charter XML
  python3 tools/fetch.py url ID URL         # one named document (for example a by-law PDF)
  python3 tools/fetch.py add ID URL FILE    # register a file a person downloaded by hand
                                            # (URL "-" when the person did not give one)
  python3 tools/fetch.py verify             # re-hash every cached file against the manifest

Rules this fetcher keeps (they are the project's fetch policy):

* One request at a time, and never more than one request per host every
  MIN_INTERVAL seconds (default 5).
* Everything fetched is cached under src-data/ and never fetched twice.
  `--refresh` revalidates with If-None-Match / If-Modified-Since instead
  of downloading again.
* 429 and 5xx are retried at most twice, waiting for `Retry-After` when
  the server gives one, otherwise 30 s then 120 s. 403 is never retried:
  a refusal is recorded and the run stops for that host.
* The User-Agent says what this is. It carries no personal details; set
  FETCH_USER_AGENT to add your own contact address if a publisher asks
  for one.
* Every document gets a record in data/source-manifest.json: URL,
  retrieval time (UTC), HTTP status, byte count, SHA-256, and the
  validators the server sent. Findings cite those records.

src-data/ is not committed. The manifest is.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "src-data")
MANIFEST = os.path.join(ROOT, "data", "source-manifest.json")
UA = os.environ.get(
    "FETCH_USER_AGENT",
    "lean-law-audit/0.1 (structural legislation audit; single-threaded, cached)")
MIN_INTERVAL = float(os.environ.get("FETCH_MIN_INTERVAL", "5"))
CIVIX = "https://www.bclaws.gov.bc.ca/civix"

_last_request = {}


class Refused(Exception):
    """The host refused the request (403 or a bot block). Not retried."""


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            return json.load(f)
    return {"documents": {}}


def save_manifest(m):
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    tmp = MANIFEST + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, MANIFEST)


def cache_path(doc_id, url):
    host = urllib.parse.urlsplit(url).netloc
    return os.path.join("src-data", host, doc_id)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _wait(host):
    last = _last_request.get(host)
    if last is not None:
        gap = time.monotonic() - last
        if gap < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - gap)
    _last_request[host] = time.monotonic()


def http_get(url, validators=None):
    """One polite GET. Returns (status, headers, body). Raises Refused on 403."""
    host = urllib.parse.urlsplit(url).netloc
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if validators:
        if validators.get("etag"):
            headers["If-None-Match"] = validators["etag"]
        if validators.get("last_modified"):
            headers["If-Modified-Since"] = validators["last_modified"]
    waits = [30, 120]
    while True:
        _wait(host)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return 304, dict(e.headers), b""
            if e.code == 403:
                raise Refused(f"403 from {host} for {url}") from None
            if e.code in (429, 500, 502, 503, 504) and waits:
                delay = waits.pop(0)
                ra = e.headers.get("Retry-After")
                if ra and ra.isdigit():
                    delay = max(delay, int(ra))
                print(f"  {e.code} from {host}; waiting {delay}s", file=sys.stderr)
                time.sleep(delay)
                continue
            raise


def fetch(doc_id, url, refresh=False, note=None):
    """Fetch one document into the cache and record it. Returns the cache path."""
    m = load_manifest()
    rec = m["documents"].get(doc_id)
    rel = cache_path(doc_id, url)
    path = os.path.join(ROOT, rel)
    if rec and os.path.exists(path) and not refresh:
        return path
    validators = rec if (rec and refresh and os.path.exists(path)) else None
    status, headers, body = http_get(url, validators)
    if status == 304:
        rec["revalidated_at"] = now_utc()
        save_manifest(m)
        print(f"  {doc_id}: not modified", file=sys.stderr)
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(body)
    os.replace(tmp, path)
    m["documents"][doc_id] = {
        "url": url,
        "retrieved_at": now_utc(),
        "http_status": status,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "content_type": headers.get("Content-Type", ""),
        "last_modified": headers.get("Last-Modified", ""),
        "etag": headers.get("ETag", ""),
        "cache": rel,
        "how": "fetched by tools/fetch.py",
        **({"note": note} if note else {}),
    }
    save_manifest(m)
    print(f"  {doc_id}: {len(body)} bytes", file=sys.stderr)
    return path


def add_local(doc_id, url, file_path, retrieved_at=None, how=None):
    """Register a file a person downloaded by hand from `url`.

    `url` "-" means the person did not say where the file came from. The
    record then says so (url and retrieved_at null) instead of guessing,
    and keeps the time the file was registered as `received_at`."""
    m = load_manifest()
    known = url != "-"
    rel = cache_path(doc_id, url) if known else os.path.join("src-data", "uploads", doc_id)
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.abspath(file_path) != path:
        shutil.copyfile(file_path, path)
    m["documents"][doc_id] = {
        "url": url if known else None,
        "retrieved_at": (retrieved_at or now_utc()) if known else retrieved_at,
        "http_status": None,
        "bytes": os.path.getsize(path),
        "sha256": sha256_file(path),
        "content_type": "",
        "last_modified": "",
        "etag": "",
        "cache": rel,
        "how": how or ("downloaded by hand and registered with tools/fetch.py add" if known else
                       "supplied by the maintainer; source URL and download time not given"),
        **({} if known else {"received_at": now_utc()}),
    }
    save_manifest(m)
    print(f"  {doc_id}: registered {m['documents'][doc_id]['bytes']} bytes", file=sys.stderr)
    return path


def civix_listing(dir_id, refresh=False):
    """Content listing of one CiviX directory: a list of dicts."""
    doc_id = f"civix-listing-{dir_id}.xml"
    url = f"{CIVIX}/content/complete/statreg/" + ("" if dir_id == "statreg" else f"{dir_id}/")
    path = fetch(doc_id, url, refresh)
    out = []
    for e in ET.parse(path).getroot():
        out.append({
            "kind": e.tag,
            "title": (e.findtext("CIVIX_DOCUMENT_TITLE") or "").strip(),
            "id": (e.findtext("CIVIX_DOCUMENT_ID") or "").strip(),
            "ext": (e.findtext("CIVIX_DOCUMENT_EXT") or "").strip(),
            "status": (e.findtext("CIVIX_DOCUMENT_STATUS") or "").strip(),
            "order": (e.findtext("CIVIX_DOCUMENT_ORDER") or "").strip(),
        })
    return out


def charter(refresh=False):
    """Walk statreg -> "-- V --" -> Vancouver Charter -> Act and fetch the whole-Act XML.

    The walk is by title, not by a remembered id, so that a renumbered
    directory is noticed rather than silently missed. BC Laws publishes the
    Charter both as one document per Part and as a single whole-Act document;
    only the whole-Act document is fetched (one request). The per-Part
    documents are recorded in data/charter-listing.json and left alone.
    """
    root = civix_listing("statreg", refresh)
    letter = [e for e in root if e["kind"] == "dir" and e["title"].strip("- ").upper() == "V"]
    if len(letter) != 1:
        sys.exit(f"expected one '-- V --' directory, found {len(letter)}")
    acts = civix_listing(letter[0]["id"], refresh)
    folder = [e for e in acts if e["kind"] == "dir" and e["title"].startswith("Vancouver Charter")]
    if len(folder) != 1:
        sys.exit(f"expected one Vancouver Charter folder, found {[e['title'] for e in folder]}")
    entries = civix_listing(folder[0]["id"], refresh)
    act_dir = [e for e in entries if e["kind"] == "dir" and e["title"] == "Act"]
    if len(act_dir) != 1:
        sys.exit(f"expected one 'Act' directory, found {[e['title'] for e in entries]}")
    docs = civix_listing(act_dir[0]["id"], refresh)
    whole = [d for d in docs if d["kind"] == "document" and d["ext"] == "xml"
             and d["title"] == "Vancouver Charter"]
    if len(whole) != 1:
        sys.exit(f"expected one whole-Act XML document, found {[d['id'] for d in whole]}")
    doc = whole[0]
    doc_id = f"{doc['id']}.xml"
    fetch(doc_id, f"{CIVIX}/document/id/complete/statreg/{doc['id']}/xml", refresh, note=doc["title"])
    listing = {
        "listed_at": load_manifest()["documents"][f"civix-listing-{act_dir[0]['id']}.xml"]["retrieved_at"],
        "folder": folder[0],
        "folder_entries": entries,
        "act_documents": docs,
        "whole_act_document": doc_id,
    }
    out = os.path.join(ROOT, "data", "charter-listing.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(listing, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {os.path.relpath(out, ROOT)}", file=sys.stderr)


def verify():
    m = load_manifest()
    bad = 0
    for doc_id, rec in sorted(m["documents"].items()):
        path = os.path.join(ROOT, rec["cache"])
        if not os.path.exists(path):
            print(f"MISSING {doc_id} ({rec['cache']})")
            bad += 1
        elif sha256_file(path) != rec["sha256"]:
            print(f"CHANGED {doc_id}")
            bad += 1
        else:
            print(f"ok      {doc_id}")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("charter")
    p.add_argument("--refresh", action="store_true")
    p = sub.add_parser("url")
    p.add_argument("id")
    p.add_argument("url")
    p.add_argument("--refresh", action="store_true")
    p = sub.add_parser("add")
    p.add_argument("id")
    p.add_argument("url")
    p.add_argument("file")
    p.add_argument("--retrieved-at", help="when the person downloaded it, UTC ISO 8601")
    p.add_argument("--how", help="how the file reached the project, in words")
    sub.add_parser("verify")
    a = ap.parse_args()
    try:
        if a.cmd == "charter":
            charter(a.refresh)
        elif a.cmd == "url":
            fetch(a.id, a.url, a.refresh)
        elif a.cmd == "add":
            add_local(a.id, a.url, a.file, a.retrieved_at, a.how)
        elif a.cmd == "verify":
            sys.exit(1 if verify() else 0)
    except Refused as e:
        sys.exit(f"REFUSED: {e}. Not retried. See SOURCES.md, 'Access'.")
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} for {e.url} after retries. Nothing was cached for it.")


if __name__ == "__main__":
    main()
