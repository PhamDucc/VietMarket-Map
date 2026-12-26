"""Install the original, pinned public npm package at image build time only."""

import base64
import hashlib
import io
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

URL = "https://registry.npmjs.org/wemap-gl-js/-/wemap-gl-js-0.0.4.tgz"
SHA = "e9b29993384c2395e5e0a607a08ac55fb93264ef5287c8aba7cd3d0d3da2e66e"


def install(blob: bytes, folder: Path) -> None:
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise ValueError("Unexpected SDK archive")
    with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("wemap-gl.js", "wemap-gl.css", "wemap-gl.js.map", "package.json", "LICENSE.txt"):
            path = "package/" + ("" if name in ("package.json", "LICENSE.txt") else "dist/") + name
            if name not in ("wemap-gl.js", "wemap-gl.css") and path not in archive.getnames():
                continue
            stream = archive.extractfile(path)
            if stream is None:
                raise ValueError(path)
            (folder / name).write_bytes(stream.read())


if __name__ == "__main__":
    vendor = Path(__file__).parent / "app/static/vendor"
    htmx = vendor / "htmx.org@2.0.4/htmx.min.js"
    if not htmx.is_file():
        with urlopen("https://unpkg.com/htmx.org@2.0.4/dist/htmx.min.js", timeout=60) as response:
            lib = response.read()
        if (
            base64.b64encode(hashlib.sha384(lib).digest())
            != b"HGfztofotfshcF7+8n44JQL2oJmowVChPTg48S+jvZoztPfvwD79OC/LTtG6dMp+"
        ):
            raise ValueError("Unexpected HTMX content")
        htmx.parent.mkdir(parents=True, exist_ok=True)
        htmx.write_bytes(lib)
    if sys.argv[1:]:
        data = Path(sys.argv[1]).read_bytes()
    else:
        with urlopen(URL, timeout=60) as response:
            data = response.read()
    install(data, vendor / "wemap-gl-js@0.0.4")
