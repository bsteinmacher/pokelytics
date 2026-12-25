"""Command line entry point."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from pokelytics.config import ROOT

API_PORT = 8787
WEB_PORT = 3100


def main() -> None:
    parser = argparse.ArgumentParser(prog="pokelytics")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve"])
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    if args.command == "serve":
        _serve(args.host)


def _serve(host: str) -> None:
    server = _ensure_web()
    env = os.environ.copy()
    env["PORT"] = str(WEB_PORT)
    env["HOSTNAME"] = host
    api = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "pokelytics.api:create_app",
            "--factory",
            "--host",
            host,
            "--port",
            str(API_PORT),
        ]
    )
    web = subprocess.Popen(["node", str(server.name)], cwd=server.parent, env=env)
    try:
        while api.poll() is None and web.poll() is None:
            time.sleep(0.4)
    except KeyboardInterrupt:
        pass
    finally:
        for proc in (api, web):
            if proc.poll() is None:
                proc.terminate()
        for proc in (api, web):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def _ensure_web() -> Path:
    web = ROOT / "web"
    standalone = web / ".next" / "standalone"
    server = _find_server(standalone)
    if _web_needs_build(web, server):
        if not (web / "package.json").is_file():
            raise SystemExit("web/ is missing. The Next.js app has to be built first.")
        subprocess.run(["npm", "run", "build"], cwd=web, check=True)
        server = _find_server(standalone)
    if server is None:
        raise SystemExit("Next.js did not produce a standalone server.")
    static_src = web / ".next" / "static"
    static_dst = server.parent / ".next" / "static"
    if static_dst.exists():
        shutil.rmtree(static_dst)
    shutil.copytree(static_src, static_dst)
    public = web / "public"
    if public.is_dir():
        public_dst = server.parent / "public"
        if public_dst.exists():
            shutil.rmtree(public_dst)
        shutil.copytree(public, public_dst)
    return server


def _web_needs_build(web: Path, server: Path | None) -> bool:
    if server is None:
        return True
    built = server.stat().st_mtime
    roots = (
        web / "src",
        web / "messages",
        web / "public",
        web / "package.json",
        web / "package-lock.json",
        web / "next.config.ts",
        web / "tsconfig.json",
    )
    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            if root.stat().st_mtime > built:
                return True
            continue
        for path in root.rglob("*"):
            if path.is_file() and path.stat().st_mtime > built:
                return True
    return False


def _find_server(standalone: Path) -> Path | None:
    direct = standalone / "server.js"
    if direct.is_file():
        return direct
    if not standalone.is_dir():
        return None
    found = sorted(standalone.rglob("server.js"))
    return found[0] if found else None


if __name__ == "__main__":
    main()
