import os
from pathlib import Path

from pokelytics.cli import _web_needs_build


def test_serve_rebuilds_when_a_web_source_is_newer_than_the_build(tmp_path: Path):
    web = tmp_path / "web"
    source = web / "src" / "page.tsx"
    source.parent.mkdir(parents=True)
    source.write_text("old", encoding="utf-8")
    server = web / ".next" / "standalone" / "server.js"
    server.parent.mkdir(parents=True)
    server.write_text("server", encoding="utf-8")
    built = server.stat().st_mtime
    os.utime(source, (built - 10, built - 10))

    assert _web_needs_build(web, None) is True
    assert _web_needs_build(web, server) is False

    os.utime(source, (built + 10, built + 10))
    assert _web_needs_build(web, server) is True
