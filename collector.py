#!/usr/bin/env python3
"""Text-only wool collector for Uppcoder Spark (2GB RAM, 10GB/mo).
Stdlib only. Polls RSS feeds slowly, keyword-filters, dedupes in SQLite,
serves /health and /latest as JSON. No images/video are ever fetched.
"""
import json, os, re, sqlite3, sys, time, urllib.request, xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "wool.db")
INTERVAL = int(os.environ.get("POLL_SECONDS", "1800"))  # 30 min: ~1-2GB/mo worst case
KEYWORDS = [k.strip() for k in os.environ.get(
    "KEYWORDS", "免费,限免,羊毛,free,credits,额度,赠送,0元,白嫖,试用").split(",") if k.strip()]
FEEDS = json.loads(os.environ.get("FEEDS_JSON", json.dumps([
    {"name": "V2EX", "url": "https://www.v2ex.com/feed/tab/all.xml"},
    {"name": "NodeSeek", "url": "https://www.nodeseek.com/rss.xml"},
    {"name": "LINUX DO", "url": "https://linux.do/latest.rss"},
])))

def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, source TEXT, title TEXT, link TEXT, seen INTEGER)")
    return c

def fetch(url, cap=512_000):
    req = urllib.request.Request(url, headers={"User-Agent": "wool-collector/1.0 (personal RSS reader)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(cap)  # hard cap: text only, protects 10GB/mo

def parse(xml_bytes):
    root = ET.fromstring(xml_bytes)
    out = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        out.append((g("guid") or g("link"), g("title"), g("link")))
    return out

def fetch_epic():
    """Epic Games Store: games free right now (public promotions API)."""
    url = ("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
           "?locale=zh-CN&country=CN&allowCountries=CN")
    data = json.loads(fetch(url))
    out = []
    for el in data["data"]["Catalog"]["searchStore"]["elements"]:
        promos = (el.get("promotions") or {}).get("promotionalOffers") or []
        free_now = any(
            o.get("discountSetting", {}).get("discountPercentage") == 0
            for group in promos for o in group.get("promotionalOffers", []))
        if not free_now:
            continue
        slug = el.get("pageSlug") or el.get("urlSlug") or el.get("id")
        out.append((f"epic:{el.get('id')}",
                    f"限免游戏: {el.get('title')} (Epic)",
                    f"https://store.epicgames.com/zh-CN/p/{slug}"))
    return out

def fetch_openrouter():
    """OpenRouter: models whose prompt+completion price is 0 (public API)."""
    data = json.loads(fetch("https://openrouter.ai/api/v1/models", cap=4_000_000))
    out = []
    for m in data.get("data", []):
        p = m.get("pricing") or {}
        try:
            if float(p.get("prompt", 1)) == 0 and float(p.get("completion", 1)) == 0:
                out.append((f"openrouter:{m['id']}",
                            f"免费模型: {m['id']} (OpenRouter)",
                            f"https://openrouter.ai/{m['id']}"))
        except (TypeError, ValueError):
            continue
    return out

EXTRA_SOURCES = [("Epic", fetch_epic), ("OpenRouter", fetch_openrouter)]

def poll_once():
    c, new = db(), []
    def add(source, gid, title, link):
        if not any(k.lower() in title.lower() for k in KEYWORDS):
            return
        cur = c.execute("INSERT OR IGNORE INTO items VALUES(?,?,?,?,?)",
                        (gid, source, title, link, int(time.time())))
        if cur.rowcount:
            new.append({"source": source, "title": title, "link": link})
    for f in FEEDS:
        try:
            for gid, title, link in parse(fetch(f["url"])):
                add(f["name"], gid, title, link)
        except Exception as e:
            print(f"[{f['name']}] {type(e).__name__}: {e}", flush=True)
    for name, fn in EXTRA_SOURCES:
        try:
            for gid, title, link in fn():
                add(name, gid, title, link)
        except Exception as e:
            print(f"[{name}] {type(e).__name__}: {e}", flush=True)
    c.commit(); c.close()
    print(f"poll done, new={len(new)}", flush=True)
    return new

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b'{"ok":true}'
        elif self.path.startswith("/latest"):
            c = db()
            rows = c.execute("SELECT source,title,link,seen FROM items ORDER BY seen DESC LIMIT 50").fetchall()
            c.close()
            body = json.dumps([dict(zip(("source","title","link","seen"), r)) for r in rows],
                              ensure_ascii=False).encode()
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    if "--once" in sys.argv:
        print(json.dumps(poll_once(), ensure_ascii=False, indent=1))
    else:
        Thread(target=lambda: [poll_once() or time.sleep(INTERVAL) for _ in iter(int, 1)], daemon=True).start()
        HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
