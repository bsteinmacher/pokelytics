"""Command line entry point."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import uvicorn

from pokelytics.api import create_app
from pokelytics.config import ROOT


def main() -> None:
    parser = argparse.ArgumentParser(prog="pokelytics")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    if args.command == "serve":
        _ensure_web()
        uvicorn.run(create_app(), host=args.host, port=args.port)


def _ensure_web() -> None:
    dist = ROOT / "web" / "dist" / "index.html"
    if dist.is_file():
        return
    web = ROOT / "web"
    if not (web / "package.json").is_file():
        return
    subprocess.run(["npm", "run", "build"], cwd=web, check=True)


if __name__ == "__main__":
    main()
