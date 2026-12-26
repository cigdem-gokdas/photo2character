"""`photo2character web`: a local page that turns a photo into a character and lets you change, move and hear it."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import subprocess
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from .. import build, spec

HERE = Path(__file__).parent
MAX_PHOTO = 40_000_000                                           # bytes
FILES = {"character.glb", "character.blend", "preview.png", "recipe.json"}      # what the page may ask for from a result
mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("text/javascript", ".js")


def folder_name(name: str) -> str:
    return re.sub(r"[^\w-]+", "-", name).strip("-").lower() or "character"


def make_handler(out: Path):
    busy = threading.Lock()                                      # one photo or build at a time

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data, ctype: str = "application/json", status: int = HTTPStatus.OK):
            data = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def ours(self) -> bool:
            """Only this page may use the server, not one elsewhere that points its name or its forms at us."""
            hosts = {f"{h}:{self.server.server_address[1]}" for h in ("127.0.0.1", "localhost")}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

        def do_GET(self):  # noqa: N802
            if not self.ours():
                return self.send_error(HTTPStatus.FORBIDDEN)
            path = unquote(self.path.split("?", 1)[0])
            if path == "/settings.json":
                return self.send({"choices": spec.CHOICES, "default": spec.DEFAULT})
            if m := re.fullmatch(r"/out/([\w-]+)/([\w.]+)", path):
                file = out / m[1] / m[2] if m[2] in FILES else None
            elif m := re.fullmatch(r"/(player/)?([\w-]+\.(?:js|css|html))", "/index.html" if path == "/" else path):
                file = (build.PLAYER if m[1] else HERE) / m[2]
            else:
                file = None
            if not file or not file.is_file():
                return self.send_error(HTTPStatus.NOT_FOUND)
            self.send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")

        def do_POST(self):  # noqa: N802
            size = int(self.headers.get("Content-Length") or 0)
            if not self.ours() or size > MAX_PHOTO:
                self.close_connection = True
                return self.send_error(HTTPStatus.FORBIDDEN)
            data = self.rfile.read(size)
            try:
                with busy:
                    if self.path == "/read":
                        with tempfile.TemporaryDirectory() as work:              # the photo is not kept
                            photo = Path(work) / "photo"
                            photo.write_bytes(data)
                            recipe, notes = build.understand(photo)
                        return self.send({"recipe": recipe, "notes": notes})
                    if self.path == "/build":
                        recipe = spec.complete(json.loads(data))
                        name = folder_name(recipe["name"])
                        build.build(recipe, out / name)
                        return self.send({"folder": f"out/{name}", "path": str((out / name).resolve())})
            except (ValueError, OSError, RuntimeError, TypeError, AttributeError) as error:
                return self.send({"error": str(error)}, status=HTTPStatus.BAD_REQUEST)
            self.send_error(HTTPStatus.NOT_FOUND)

    return Handler


def open_url(url: str) -> None:
    """The default browser; inside WSL the one of Windows, which can reach the address too."""
    if "WSL_DISTRO_NAME" in os.environ and (explorer := shutil.which("explorer.exe")):
        subprocess.Popen([explorer, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(url)


def run(out: Path, port: int, browser: bool) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(out))
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"{url}   (Ctrl+C ends it)", flush=True)
    if browser:
        open_url(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
