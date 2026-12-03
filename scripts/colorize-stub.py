"""Stub server coloring untuk scripts/test-colorize.ts (tanpa GPU): membalik warna halaman."""
import io
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image, ImageOps


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.headers.get("X-Token") != "t":
            self.send_error(401)
            return
        body = self.rfile.read(int(self.headers["Content-Length"]))
        msg = BytesParser(policy=HTTP).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body
        )
        parts = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in msg.iter_parts()}
        assert parts.get("reference"), "reference kosong"
        img = ImageOps.invert(Image.open(io.BytesIO(parts["page"])).convert("RGB"))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.end_headers()
        self.wfile.write(buf.getvalue())


HTTPServer(("127.0.0.1", 7861), Handler).serve_forever()
