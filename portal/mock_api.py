"""A stand-in for the portal worker (portal/worker.js), to try the author portal on your own computer.

It signs you in as any GitHub login you type (no GitHub involved), keeps uploads in a temporary folder,
and applies a submission with tools/portal_apply.py to a temporary copy of the data, never to the repo
itself. Its answer (published, waiting for a review, or refused) shows in the portal like the real one.

    python portal/mock_api.py                       (listens on http://127.0.0.1:8788)
    PORTAL_API=http://127.0.0.1:8788 mkdocs serve   (then open /serum/authors/edit/)

On Windows PowerShell: $env:PORTAL_API="http://127.0.0.1:8788"; mkdocs serve
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from base64 import b64decode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix="portal-mock-")
PORT = int(os.environ.get("PORT", "8788"))
STATE = {}  # login -> {"number", "status", "message", "request", "updated"}
LOCK = threading.Lock()


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def github_id(login):
    """The GitHub account number the author files know for this login (as GitHub would give it), else 1."""
    folder = os.path.join(ROOT, "data", "serum", "authors")
    for name in os.listdir(folder):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        if re.search(r"(?mi)^github: *%s *$" % re.escape(login), text):
            m = re.search(r"(?m)^github_id: *(\d+)", text)
            if m:
                return int(m.group(1))
    return 1


def apply(login, request, uploads):
    """Apply a submission to a fresh copy of the data, as the workflow would, and keep the outcome."""
    work = tempfile.mkdtemp(prefix="apply-", dir=WORK)
    for name in ("data", "tools", "mkdocs.yml"):
        src = os.path.join(ROOT, name)
        (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(work, name))
    shutil.copytree(os.path.join(ROOT, "theme", "assets", "img"), os.path.join(work, "theme", "assets", "img"))
    os.makedirs(os.path.join(work, "portal", "uploads"))
    with open(os.path.join(work, "portal", "request.json"), "w", encoding="utf-8") as f:
        json.dump(request, f, indent=2)
    for name, data in uploads.items():
        with open(os.path.join(work, "portal", "uploads", os.path.basename(name)), "wb") as f:
            f.write(data)
    time.sleep(2)  # "checking"
    r = subprocess.run([sys.executable, os.path.join(work, "tools", "portal_apply.py"), "--root", work,
                        "--result", os.path.join(work, "result.json"), "--summary", os.path.join(work, "summary.md")],
                       capture_output=True, text=True, encoding="utf-8")
    with open(os.path.join(work, "result.json"), encoding="utf-8") as f:
        result = json.load(f)
    with open(os.path.join(work, "summary.md"), encoding="utf-8") as f:
        summary = f.read()
    print("\n--- %s: exit %d ---\n%s\n(files in %s)" % (login, r.returncode, summary, work), flush=True)
    with LOCK:
        s = STATE[login.lower()]
        s["message"] = summary
        s["updated"] = now()
        if r.returncode != 0:
            s["status"], s["state"] = "refused", "closed"
        elif result.get("auto"):
            s["status"], s["state"] = "published", "merged"
        else:
            s["status"], s["state"] = "review", "open"


class Handler(BaseHTTPRequestHandler):
    def cors(self):
        origin = self.headers.get("Origin")
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def reply(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.cors()
        self.end_headers()
        self.wfile.write(body)

    def user(self):
        auth = self.headers.get("Authorization", "")
        return auth[len("Bearer mock."):] if auth.startswith("Bearer mock.") else ""

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/login":
            back = q.get("return", [""])[0]
            page = ('<!doctype html><meta charset="utf-8"><title>Mock sign-in</title>'
                    '<body style="font:16px system-ui;background:#05080a;color:#e8f4f6;padding:40px">'
                    '<h1>Mock GitHub sign-in</h1><p>Sign in as any GitHub login (e.g. mkalkbrenner, a verified author).</p>'
                    '<form action="/signed-in"><input type="hidden" name="return" value="%s">'
                    '<input name="login" value="mkalkbrenner" autofocus> <button>Sign in</button></form>') % back.replace('"', "")
            body = page.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if url.path == "/signed-in":
            login = q.get("login", ["someone"])[0].strip() or "someone"
            self.send_response(302)
            self.send_header("Location", q.get("return", ["/"])[0] + "#portal=mock." + quote(login))
            self.end_headers()
            return
        login = self.user()
        if not login:
            return self.reply({"error": "Please sign in again."}, 401)
        if url.path == "/api/me":
            return self.reply({"login": login, "id": 1})
        if url.path == "/api/pending":
            with LOCK:
                s = STATE.get(login.lower())
            if not s:
                return self.reply({"pull": None})
            return self.reply({
                "pull": {"number": s["number"], "url": "https://github.com/", "state": s["state"], "status": s["status"],
                         "created": s["updated"], "updated": s["updated"], "message": s["message"]},
                "request": s["request"] if s["state"] == "open" else None,
            })
        self.reply({"error": "Not found."}, 404)

    def do_POST(self):
        url = urlparse(self.path)
        login = self.user()
        if not login:
            return self.reply({"error": "Please sign in again."}, 401)
        size = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(size)
        if url.path == "/api/upload":
            q = parse_qs(url.query)
            name = os.path.basename(q.get("name", ["file.cROMc"])[0])
            tag = "serum/%s/v%s-mock" % (q.get("slug", ["x"])[0], q.get("version", ["new"])[0])
            with open(os.path.join(WORK, name), "wb") as f:
                f.write(data)
            time.sleep(1)
            return self.reply({"release_id": 1, "tag": tag, "asset": name, "size": len(data),
                               "url": "https://github.com/PastorL69/ppucdmdorg/releases/download/%s/%s" % (tag, quote(name))})
        if url.path == "/api/submit":
            body = json.loads(data)
            req = body["request"]
            req.update({"version": 1, "login": login, "github_id": github_id(login), "submitted": now()})
            uploads = {k: b64decode(v) for k, v in (body.get("uploads") or {}).items()}
            with LOCK:
                n = STATE.get(login.lower(), {}).get("number", 0) + 1
                STATE[login.lower()] = {"number": n, "status": "checking", "state": "open", "message": "",
                                        "request": req, "updated": now()}
            threading.Thread(target=apply, args=(login, req, uploads), daemon=True).start()
            return self.reply({"number": n, "url": "https://github.com/"})
        self.reply({"error": "Not found."}, 404)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    print("Mock portal worker on http://127.0.0.1:%d (work files in %s)" % (PORT, WORK), flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
