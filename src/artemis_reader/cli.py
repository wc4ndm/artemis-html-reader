"""Command-line interface for artemis-html-reader."""
from __future__ import annotations
from pathlib import Path
import argparse
import json

from .build import verify_reader, write_reader
from .config import load_config
from .corpus import build_corpus
from .images import inventory_images

def _json(value): print(json.dumps(value, ensure_ascii=False, indent=2))
def _auto_config(ast_dir: Path) -> dict:
    files = sorted(path.name for path in ast_dir.glob("*.ast"))
    if not files: raise ValueError(f"No .ast files found in {ast_dir}")
    return {"title": "Image inventory", "language": "zh", "volumes": [{"number": 1, "title": "Inventory", "chapters": files}]}

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="artemis-reader", description="Build offline HTML readers from Artemis AST scripts")
    sub = parser.add_subparsers(dest="command", required=True)
    inventory = sub.add_parser("inventory", help="List bg image commands and their zero-based AST occurrences")
    inventory.add_argument("--ast-dir", type=Path, required=True)
    inventory.add_argument("--out", type=Path, required=True)
    build = sub.add_parser("build", help="Build a self-contained offline reader")
    build.add_argument("--ast-dir", type=Path, required=True)
    build.add_argument("--config", type=Path, required=True)
    build.add_argument("--whitelist", type=Path)
    build.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify", help="Rebuild from source and verify the HTML payload and offline constraints")
    verify.add_argument("--ast-dir", type=Path, required=True)
    verify.add_argument("--config", type=Path, required=True)
    verify.add_argument("--whitelist", type=Path)
    verify.add_argument("--html", type=Path, required=True)
    verify.add_argument("--report", type=Path)
    verify.add_argument("--node", type=Path, help="Optional Node.js used to check inline JavaScript syntax")
    args = parser.parse_args(argv)
    if args.command == "inventory":
        corpus = build_corpus(args.ast_dir, _auto_config(args.ast_dir))
        result = inventory_images(corpus)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _json({"output": str(args.out), "candidates": len(result["candidates"]),
               "occurrences": sum(len(item["occurrences"]) for item in result["candidates"])})
        return 0
    config = load_config(args.config)
    if args.command == "build":
        _json(write_reader(args.ast_dir, config, args.whitelist, args.out))
        return 0
    result = verify_reader(args.ast_dir, config, args.whitelist, args.html, args.report, args.node)
    _json({key: value for key, value in result.items() if key != "checks"})
    return 0 if result["passed"] else 1
