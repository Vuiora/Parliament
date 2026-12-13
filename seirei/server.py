import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .demo import MOTION, OPTIONS, SEATS
from .engine import describe, field
from .jev import DEFAULTS
from .minority import DEFAULTS as MINORITY_DEFAULTS
from .project import available


WEB = Path(__file__).parent / "web"
WRITE_HEADER = "X-Seirei"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/council.js": ("council.js", "text/javascript"),
          "/agent.js": ("agent.js", "text/javascript"),
          "/jev.js": ("jev.js", "text/javascript"),
          "/authority.js": ("authority.js", "text/javascript"),
          "/command.js": ("command.js", "text/javascript"),
          "/priority.js": ("priority.js", "text/javascript"),
          "/steps.js": ("steps.js", "text/javascript"),
          "/explorer.js": ("explorer.js", "text/javascript"),
          "/session.js": ("session.js", "text/javascript"),
          "/replay.js": ("replay.js", "text/javascript"),
          "/explorer.css": ("explorer.css", "text/css"),
          "/style.css": ("style.css", "text/css"), "/logo.svg": ("logo.svg", "image/svg+xml")}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime="application/json"):
        if mime == "application/json":
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.reply(400 if isinstance(exc, (ValueError, OSError)) else 500, {"error": describe(exc)})

    do_POST = do_GET

    def dispatch(self):
        app = self.server.workbench
        host = self.headers.get("Host", "")
        if (host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
                or self.headers.get("Origin", "http://" + host) != "http://" + host
                or self.headers.get("Sec-Fetch-Site") == "cross-site"):
            return self.reply(403, {"error": "仅接受本机同源访问"})
        path = urlsplit(self.path).path
        if self.command == "GET":
            if path in STATIC:
                filename, mime = STATIC[path]
                return self.reply(200, (WEB / filename).read_bytes(), mime)
            if path == "/api/config":
                folders = []
                files = available(app.root, folders=folders)
                return self.reply(200, {"root": str(app.root), "project": app.root.name,
                                        "files": files, "image": app.sandbox.image,
                                        "agent": True, "councilAgent": True, "autoCreate": True, "folders": folders,
                                        "folderAccess": True, "weightedOnly": True, "jev": DEFAULTS,
                                        "minorityResearch": MINORITY_DEFAULTS, "multiStep": True,
                                        "splitIdentities": True, "stepEvidence": True, "allProposalReview": True,
                                        "stepTokenRecovery": True, "sessionExplorer": True,
                                        "assignedWeights": True, "constitution": app.constitution.read(), "commandMode": True,
                                        "customOutputLimit": True, "priorityRanking": True,
                                        "timeout": app.sandbox.timeout, "key": bool(app.key),
                                        "demo": OPTIONS if app.allow_demo else None,
                                        "history": app.history(), "writeHeader": WRITE_HEADER,
                                        "council": True, "pricing": True, "proposals": True, "backoff": True,
                                        "classify": True, "performanceTopK": True, "topExtras": True, "jsonReplies": True,
                                        "exampleMotion": MOTION, "exampleSeats": SEATS})
            if path == "/api/docker":
                return self.reply(200, {"digest": app.sandbox.check()})
            if path == "/api/constitution":
                return self.reply(200, app.constitution.read())
            if path == "/api/models":
                return self.reply(200, {"models": app.models()})
            if path == "/api/step-models":
                return self.reply(200, app.step_directory())
            if path == "/api/runs":
                return self.reply(200, app.history())
            if path.startswith("/api/runs/"):
                focus = parse_qs(urlsplit(self.path).query).get("model", [None])[0]
                return self.reply(200, app.get(path[10:]).view(focus=focus))
        else:
            if self.headers.get_content_type() != "application/json" or self.headers.get(WRITE_HEADER) != "1":
                return self.reply(403, {"error": "需要本机工作台请求头"})
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 524288:
                raise ValueError("请求大小无效")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("需要 JSON 对象")
            if path == "/api/constitution":
                return self.reply(200, app.save_constitution(data))
            if path == "/api/advice":
                return self.reply(200, app.advice_action(data))
            if path == "/api/step-resolution":
                return self.reply(200, app.resolve_steps(data))
            if path == "/api/key":
                key = field(data.get("key"), 512, "API 密钥", optional=True)
                if key and (not key.isascii() or not key.isprintable() or " " in key):
                    raise ValueError("API 密钥格式无效")
                app.key = key
                return self.reply(200, {"key": bool(key)})
            if path == "/api/estimate":
                return self.reply(200, app.estimate(data))
            if path == "/api/classify":
                return self.reply(200, app.classify(data))
            if path == "/api/agent":
                return self.reply(200, app.agent_action(data))
            if path == "/api/runs":
                return self.reply(202, app.start(data))
            if path == "/api/cancel":
                run = app.get(data.get("id"))
                run.cancel()
                return self.reply(200, run.view(short=True))
            if path == "/api/deploy":
                return self.reply(200, app.deploy(data.get("id"), data.get("model"), data.get("confirm")))
        self.reply(404, {"error": "页面或接口不存在"})


def make_server(app, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.workbench = app
    return server
