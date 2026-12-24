"""The reader: a small web page about your projects that only this computer can open."""
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import memory as m

PAGE = m.KIT / "reader"
PORT = int(os.environ.get("MEMORY_KIT_PORT", "47615"))
STOP_AFTER = 45 * 60
LOG = m.HOME / ".cache/memory-kit/reader.log"
IMAGES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml",
}
ASSETS = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".svg": "image/svg+xml"}
writing = threading.Lock()


def title_of(text, fallback):
    found = re.search(r"^#\s+(.+)$", re.sub(r"```.*?```", "", text, flags=re.S), re.M)
    return re.sub(r"[*_`]|\[([^\]]*)\]\([^)]*\)", r"\1", found.group(1)).strip() if found else fallback


def markdown_files(root, only=None):
    result = []
    for here, dirs, files in os.walk(root):
        top = Path(here) == root
        dirs[:] = sorted(d for d in dirs if d not in m.SKIP and (not d.startswith(".") or d == ".ai") and not (only and top and d not in only))
        for f in sorted(files):
            p = Path(here) / f
            if f.lower().endswith(".md") and not p.is_symlink() and not (only and top and f not in only):
                result.append(p)
    return result


def describe(path, root, title=None):
    text = m.read(path)
    data, body = m.front_matter(text)
    rel = path.relative_to(root)
    parent = rel.parent.as_posix()
    kind = "index" if rel.as_posix() == ".ai/MEMORY.md" else "topic" if parent.startswith(".ai/memory") else \
        "old" if parent.startswith((".ai/archive", ".ai/arsip")) else "doc"
    return {
        "id": m.mark(path), "path": rel.as_posix(), "folder": "" if parent == "." else parent, "kind": kind,
        "title": title or title_of(body, data.get("name") or path.stem), "tokens": m.tokens(path), "changed": path.stat().st_mtime,
    }


def reading_list(body, index):
    """The rows of the last table: which work leads to which files."""
    rows = []
    for line in m.section(body, "Read when needed").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or re.fullmatch(r"[-: ]*", cells[0]):
            continue
        targets = [{"id": m.mark(p), "label": label, "tokens": m.tokens(p)} for label, _, p in m.links(cells[1], index.parent) if p.is_file()]
        if targets:
            rows.append({"when": cells[0], "files": targets})
    return rows


def collect(conf):
    """Reads every folder again, so the page always shows what is on disk."""
    files, projects = {}, []

    def keep(info, path, root, group):
        files[info["id"]] = {**info, "file": path, "root": root, "group": group}
        return info

    for group, root in m.projects(conf):
        only = conf["folders"].get(root.relative_to(conf["projects"]).as_posix(), {}).get("only")
        docs = [keep(describe(p, root), p, root, "project") for p in markdown_files(root, set(only) if only else None)]
        order = {"index": 0, "topic": 1, "doc": 2, "old": 3}
        docs.sort(key=lambda d: (order[d["kind"]], d["path"] != "README.md", d["folder"] != "", d["path"].lower()))
        index = root / ".ai/MEMORY.md"
        data, body = m.front_matter(m.read(index)) if index.is_file() else ({}, "")
        fix, review = m.check(root)
        projects.append({
            "id": m.mark(root), "name": m.field(data, "project") or root.name, "group": group, "where": m.short(root),
            "status": m.field(data, "status"), "updated": m.field(data, "updated"), "has": index.is_file(),
            "summary": m.section(body, "Summary"), "now": m.bullets(m.section(body, "Now")), "rules": m.bullets(m.section(body, "Rules")),
            "reading": reading_list(body, index), "tokens": m.tokens(index), "fix": fix, "review": review,
            "map": (root / "graphify-out/graph.html").is_file(), "docs": docs,
        })
    notes, home = [], m.notes_folder()
    for p in sorted(home.glob("*.md")):
        data, _ = m.front_matter(m.read(p))
        info = describe(p, home, "" if p.name == "MEMORY.md" else data.get("name", p.stem).replace("-", " ").capitalize())
        info["kind"], info["about"] = "note-index" if p.name == "MEMORY.md" else "note", data.get("description", "")
        notes.append(keep(info, p, home, "notes"))
    archive, base = [], conf["archive"]
    for p in sorted({*base.parent.glob("*/README.md"), *(base / "notes").glob("*.md"), *(base / "catatan").glob("*.md")}):
        archive.append(keep(describe(p, base.parent), p, base.parent, "archive"))
    copies = sorted(p.name for p in base.glob("20*") if p.is_dir())
    return files, {
        "projects": projects, "notes": notes, "archive": archive, "archived": copies[-1][:10] if copies else "",
        "limit": round(m.INDEX_LIMIT[1] / 4), "lang": conf["lang"], "editor": conf["editor"], "where": m.short(conf["projects"]),
    }


def stamp(conf):
    """Changes when any document changes."""
    seen = hashlib.sha1()
    places = [(r, conf["folders"].get(r.relative_to(conf["projects"]).as_posix(), {}).get("only")) for _, r in m.projects(conf)]
    for root, only in [*places, (m.notes_folder(), None)]:
        for p in markdown_files(root, set(only) if only else None) if root.is_dir() else []:
            seen.update(f"{p}{p.stat().st_mtime_ns}".encode())
    return seen.hexdigest()


def archive_one(conf, doc):
    path = doc["file"]
    if doc["kind"] == "index":
        folder = m.old_folder(path.parent.parent)
        folder.mkdir(exist_ok=True)
        to = m.free(folder / f"{m.today()}-MEMORY.md")
        shutil.copy2(path, to)
    elif doc["kind"] == "topic":
        folder = m.old_folder(doc["root"])
        folder.mkdir(exist_ok=True)
        to = m.free(folder / f"{m.today()}-{path.name}")
        path.rename(to)
    elif doc["kind"] == "note":
        index, owner = path.parent / "MEMORY.md", m.owner_of_note(conf, path.name)
        folder = (m.old_folder(owner) if owner else conf["archive"]) / "notes"
        folder.mkdir(parents=True, exist_ok=True)
        to = m.free(folder / f"{m.today()}-{path.name}")
        lines = m.read(index).splitlines(keepends=True) if index.is_file() else []
        rows = [line for line in lines if f"]({path.name})" in line]
        to.write_text(m.read(path).rstrip() + ("\n\n## Index line\n\n" + "".join(rows) if rows else "\n"), encoding="utf-8")
        if rows:
            draft = index.with_suffix(".tmp")
            draft.write_text("".join(line for line in lines if line not in rows), encoding="utf-8")
            draft.replace(index)
        path.unlink()
    else:
        raise ValueError("not-memory")
    return m.short(to)


def excerpt(text, at):
    """Whole words around a hit, without Markdown signs."""
    start, end = max(0, at - 50), min(len(text), at + 130)
    part = text[text.rfind(" ", 0, start) + 1 if start else 0: text.find(" ", end) if text.find(" ", end) > 0 else len(text)]
    return re.sub(r"\s+", " ", re.sub(r"\]\([^)\s]*\)?|-{3,}|[#*`|>\[]|^\s*[-:]+", " ", part, flags=re.M)).strip()


def search(words, files):
    words = words.lower().split()
    hits = []
    for d in files.values():
        if d["kind"] == "old":
            continue
        text = re.sub(r"\A\s*# .*\n", "", m.front_matter(m.read(d["file"]))[1])
        low, title = text.lower(), (d["title"] + " " + d["path"]).lower()
        if not all(w in low or w in title for w in words):
            continue
        at = min((i for i in (low.find(w) for w in words) if i >= 0), default=-1)
        part = excerpt(text, at) if at >= 0 else ""
        in_title = sum(w in d["title"].lower() for w in words)
        hits.append((-in_title, d["kind"] == "doc", -sum(low.count(w) for w in words), {"id": d["id"], "part": part}))
    hits.sort(key=lambda h: h[:3])
    return [h[3] for h in hits[:40]]


class Server(ThreadingHTTPServer):
    def handle_error(self, request, address):
        """A closed tab is not worth a line in the log."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, address)


class Reader(BaseHTTPRequestHandler):
    key = secrets.token_urlsafe(24)
    last = time.monotonic()
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def send(self, body, kind="application/json; charset=utf-8", code=200, csp="default-src 'none'", cache="no-store"):
        if not isinstance(body, bytes):
            body = (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode()
        self.send_response(code)
        for k, v in {
            "Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": cache, "Content-Security-Policy": csp,
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        }.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def refuse(self, code, reason):
        self.close_connection = True
        self.send({"error": reason}, code=code)

    def known(self):
        # Turns away other websites that try to reach this page through the browser.
        Reader.last = time.monotonic()
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def keyed(self):
        return secrets.compare_digest(self.headers.get("X-Key", ""), self.key)

    def do_GET(self):
        if not self.known():
            return self.refuse(403, "host")
        url = urllib.parse.urlsplit(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        if url.path == "/":
            nonce = secrets.token_urlsafe(16)
            body = m.read(PAGE / "index.html").replace("%NONCE%", nonce).replace("%KEY%", self.key)
            return self.send(body, "text/html; charset=utf-8", csp=(
                f"default-src 'none'; script-src 'self' 'nonce-{nonce}'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                "font-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"))
        if url.path == "/alive":
            return self.send({"memory-kit": True, "from": str(PAGE)})
        if re.fullmatch(r"/(?:lib/|fonts/)?[a-z0-9.-]+\.(?:js|css|woff2|svg)", url.path) and (PAGE / url.path[1:]).is_file():
            file = PAGE / url.path[1:]
            return self.send(file.read_bytes(), ASSETS[file.suffix], cache="max-age=86400" if "/" in url.path[1:] else "no-store")
        conf = m.config()
        if url.path.startswith("/map/"):
            for _, root in m.projects(conf):
                graph = root / "graphify-out/graph.html"
                if m.mark(root) == url.path[5:] and graph.is_file():
                    body = re.sub(r"<script[^>]*vis-network[^>]*>", '<script src="/lib/vis-network.min.js">', m.read(graph))
                    # Another tool made this page, so it runs apart from this one.
                    return self.send(body, "text/html; charset=utf-8", csp="sandbox allow-scripts; frame-ancestors 'none'")
            return self.refuse(404, "gone")
        if url.path == "/image":
            if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                return self.refuse(403, "host")
            d = collect(conf)[0].get(q.get("id", ""))
            if d:
                p, root = (d["file"].parent / q.get("src", "")).resolve(), d["root"].resolve()
                if p.suffix.lower() in IMAGES and root in p.parents and p.is_file() and not m.SKIP & set(p.relative_to(root).parts):
                    return self.send(p.read_bytes(), IMAGES[p.suffix.lower()], csp="default-src 'none'; style-src 'unsafe-inline'; sandbox")
            return self.refuse(404, "gone")
        if not self.keyed():
            return self.refuse(403, "key")
        if url.path == "/api/all":
            return self.send(collect(conf)[1])
        if url.path == "/api/stamp":
            return self.send({"stamp": stamp(conf)})
        if url.path == "/api/doc":
            d = collect(conf)[0].get(q.get("id", ""))
            if not d:
                return self.refuse(404, "gone")
            data, body = m.front_matter(m.read(d["file"]))
            return self.send({"id": d["id"], "body": body, "about": data.get("description", ""), "file": str(d["file"]), "where": m.short(d["file"]),
                              "changed": datetime.date.fromtimestamp(d["changed"]).isoformat()})
        if url.path == "/api/search" and q.get("q", "").strip():
            return self.send(search(q["q"][:200], collect(conf)[0]))
        return self.refuse(404, "gone")

    def do_POST(self):
        if not self.known() or not self.keyed():
            return self.refuse(403, "key")
        size = int(self.headers.get("Content-Length") or 0)
        if size > 2000:
            return self.refuse(413, "size")
        try:
            data, conf = json.loads(self.rfile.read(size) or b"{}"), m.config()
            with writing:
                if self.path == "/api/archive-all":
                    count, to = m.archive_all(conf)
                    return self.send({"count": count, "to": m.short(to)})
                if self.path == "/api/archive":
                    d = collect(conf)[0].get(str(data.get("id")))
                    return self.send({"to": archive_one(conf, d)}) if d else self.refuse(404, "gone")
                if self.path == "/api/new":
                    root = next((r for _, r in m.projects(conf) if m.mark(r) == data.get("id")), None)
                    if not root:
                        return self.refuse(404, "gone")
                    m.new(root, "id" if data.get("lang") == "id" else "en", False)
                    return self.send({"id": m.mark(root / ".ai/MEMORY.md")})
        except (ValueError, OSError) as e:
            return self.refuse(400, str(e))
        return self.refuse(404, "gone")


def alive():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/alive", timeout=1) as r:
            return json.load(r).get("memory-kit") is True
    except (OSError, ValueError):
        return False


def serve():
    server = Server(("127.0.0.1", PORT), Reader)
    server.daemon_threads = True

    def watch():
        while time.monotonic() - Reader.last < STOP_AFTER:
            time.sleep(30)
        server.shutdown()

    threading.Thread(target=watch, daemon=True).start()
    server.serve_forever()


def open_page():
    if not alive():
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "w") as log:
            subprocess.Popen([sys.executable, __file__], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        for _ in range(50):
            if alive():
                break
            time.sleep(0.1)
        else:
            sys.exit(f"The reader did not start. See {LOG}")
    webbrowser.open(f"http://127.0.0.1:{PORT}/")
    print("The reader is open in your browser. You can close this window.")


if __name__ == "__main__":
    serve()
