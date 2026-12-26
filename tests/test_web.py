import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from photo2character import build, spec, web


@pytest.fixture
def ask(tmp_path, monkeypatch):
    def fake(recipe, folder):
        folder.mkdir(parents=True)
        (folder / "character.glb").write_bytes(b"glTF")

    monkeypatch.setattr(build, "build", fake)
    server = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(tmp_path))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(path, body=None, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", body, headers)
        try:
            with urllib.request.urlopen(request) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    yield ask
    server.shutdown()


@pytest.mark.parametrize("path", ["/", "/app.js", "/style.css", "/player/character.js", "/player/companion.js", "/player/lips.js",
                                  "/settings.json"])
def test_the_page_has_its_files(ask, path):
    assert ask(path)[0] == 200


def test_build_and_fetch(ask):
    status, answer = ask("/build", json.dumps(spec.DEFAULT | {"name": "Ayşe Nur"}).encode())
    folder = json.loads(answer)["folder"]
    assert status == 200 and folder == "out/ayşe-nur"
    assert ask("/" + urllib.request.quote(folder) + "/character.glb") == (200, b"glTF")


def test_mistakes_are_told(ask):
    status, answer = ask("/build", b'{"skin": "red"}')
    assert status == 400 and "colour" in json.loads(answer)["error"]
    assert ask("/build", b"[]")[0] == 400


@pytest.mark.parametrize("path", ["/out/../secret", "/out/a/other.txt", "/__init__.py", "/player/../cli.py"])
def test_nothing_else_is_served(ask, path):
    assert ask(path)[0] == 404


def test_other_pages_are_kept_out(ask):
    assert ask("/", Host="evil.example")[0] == 403
    assert ask("/build", b"{}", Origin="https://evil.example")[0] == 403
