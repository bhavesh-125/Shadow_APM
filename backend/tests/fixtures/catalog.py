"""Standalone Python standard-library REST fixture with synthetic records."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re


class Catalog(BaseHTTPRequestHandler):
    def do_GET(self):
        match = re.fullmatch(r"/v1/items/([0-9]+)(?:\?page=([0-9]+))?", self.path)
        if not match:
            self.send_error(404)
            return
        body = json.dumps({"id": int(match[1]), "page": int(match[2] or 1)}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 9201), Catalog) as server:
        server.serve_forever()
