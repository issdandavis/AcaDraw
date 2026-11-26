"""Command-line entry point for the AcaDraw-to-Clay vision curriculum."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .curriculum import DatasetError, build_dataset, build_generation_plan, load_json, validate_spec


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="validate a curriculum specification")
    check.add_argument("--spec", required=True, type=Path)

    plan = sub.add_parser("plan", help="emit an offline AcaDraw generation/review queue")
    plan.add_argument("--spec", required=True, type=Path)
    plan.add_argument("--out", required=True, type=Path)

    build = sub.add_parser("build", help="build gated Clay multimodal JSONL files")
    build.add_argument("--spec", required=True, type=Path)
    build.add_argument("--reviews", required=True, type=Path)
    build.add_argument("--images", required=True, type=Path)
    build.add_argument("--out", required=True, type=Path)
    build.add_argument("--tongues", action="store_true", help="attach real six-Tongues label receipts")
    build.add_argument("--loom-root", type=Path, default=Path(r"C:\dev\loom"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        spec = load_json(args.spec)
        if args.command == "check":
            validate_spec(spec)
            print(json.dumps({"status": "PASS", "items": len(spec["items"]), "dataset_id": spec["dataset_id"]}))
            return 0
        if args.command == "plan":
            rows = build_generation_plan(spec)
            _write_jsonl(args.out, rows)
            print(json.dumps({"status": "PASS", "rows": len(rows), "out": str(args.out)}))
            return 0
        receipt = build_dataset(
            spec,
            load_json(args.reviews),
            args.images,
            args.out,
            with_tongues=args.tongues,
            loom_root=args.loom_root,
        )
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0 if receipt["gate"] == "PASS" else 2
    except (DatasetError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
