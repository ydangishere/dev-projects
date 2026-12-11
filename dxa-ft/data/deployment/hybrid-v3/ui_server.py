
import sys, json, urllib.request, urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API = sys.argv[1].rstrip("/")
PORT = int(sys.argv[2])
HTML = Path(sys.argv[3])

class Handler(BaseHTTPRequestHandler):

    def send_data(self, code, data, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, code, obj):
        self.send_data(
            code,
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8"
        )

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)

    def proxy(self, path, data=None):
        req = urllib.request.Request(
            API + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method="GET" if data is None else "POST"
        )

        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                self.send_data(
                    r.status, r.read(),
                    r.headers.get("Content-Type", "application/json")
                )
        except urllib.error.HTTPError as e:
            self.send_data(
                e.code, e.read(),
                "application/json; charset=utf-8"
            )
        except Exception as e:
            self.send_json(502, {"error": str(e)})

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_data(
                200, HTML.read_bytes(), "text/html; charset=utf-8"
            )
        elif self.path == "/api/health":
            self.proxy("/health")
        elif self.path == "/api/ready":
            self.proxy("/ready")
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        routes = {
            "/api/search": "/search",
            "/api/answer": "/answer"
        }

        if self.path not in routes:
            return self.send_json(404, {"error": "Not found"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1000000:
                return self.send_json(400, {"error": "Invalid request size"})

            data = self.rfile.read(length)
            json.loads(data.decode("utf-8"))
            self.proxy(routes[self.path], data)

        except Exception as e:
            self.send_json(400, {"error": str(e)})

if __name__ == "__main__":
    print("DXA-FT UI ready:", PORT, flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
