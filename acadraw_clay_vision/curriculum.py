"""Build a leakage-resistant, provenance-gated scientific vision curriculum."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, UnidentifiedImageError

from .tongues import TongueBridgeError, make_receipt


SCHEMA_VERSION = 1
ALLOWED_SPLITS = {"train", "validation", "test"}
ALLOWED_FORMATS = {"PNG", "JPEG", "WEBP"}
ALLOWED_LICENSE_STATUSES = {"unverified", "verified"}
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,79}$")


class DatasetError(ValueError):
    """The dataset is unsafe, ambiguous, or structurally invalid."""


def load_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise DatasetError(f"{path}: expected a JSON object")
    return value


def _require_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DatasetError(f"{label} must be a non-empty string")
    return value.strip()


def validate_spec(spec: dict[str, Any]) -> dict[str, Any]:
    if spec.get("schema_version") != SCHEMA_VERSION:
        raise DatasetError(f"schema_version must be {SCHEMA_VERSION}")
    dataset_id = _require_text(spec.get("dataset_id"), "dataset_id")
    if not SAFE_ID.fullmatch(dataset_id):
        raise DatasetError("dataset_id must use lowercase letters, numbers, dot, dash, or underscore")

    rights = spec.get("rights")
    if not isinstance(rights, dict):
        raise DatasetError("rights must be an object")
    for field in ("provider", "terms_url", "generated_output_license"):
        _require_text(rights.get(field), f"rights.{field}")
    if rights.get("license_status") not in ALLOWED_LICENSE_STATUSES:
        raise DatasetError("rights.license_status must be unverified or verified")
    if not isinstance(rights.get("training_use_authorized"), bool):
        raise DatasetError("rights.training_use_authorized must be true or false")

    items = spec.get("items")
    if not isinstance(items, list) or not items:
        raise DatasetError("items must be a non-empty list")
    ids: set[str] = set()
    family_split: dict[str, str] = {}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise DatasetError(f"items[{index}] must be an object")
        item_id = _require_text(item.get("id"), f"items[{index}].id")
        if not SAFE_ID.fullmatch(item_id) or item_id in ids:
            raise DatasetError(f"invalid or duplicate item id: {item_id}")
        ids.add(item_id)
        family = _require_text(item.get("family"), f"{item_id}.family")
        _require_text(item.get("prompt"), f"{item_id}.prompt")
        target = item.get("target")
        if not isinstance(target, dict):
            raise DatasetError(f"{item_id}.target must be an object")
        _require_text(target.get("canonical_caption"), f"{item_id}.target.canonical_caption")
        if not isinstance(target.get("entities"), list) or not isinstance(target.get("relations"), list):
            raise DatasetError(f"{item_id}.target entities and relations must be lists")
        questions = item.get("questions", [])
        if not isinstance(questions, list):
            raise DatasetError(f"{item_id}.questions must be a list")
        for q_index, question in enumerate(questions):
            if not isinstance(question, dict):
                raise DatasetError(f"{item_id}.questions[{q_index}] must be an object")
            _require_text(question.get("question"), f"{item_id}.questions[{q_index}].question")
            _require_text(question.get("answer"), f"{item_id}.questions[{q_index}].answer")
        split = item.get("split") or _split_for_family(dataset_id, family)
        if split not in ALLOWED_SPLITS:
            raise DatasetError(f"{item_id}.split must be train, validation, or test")
        prior = family_split.setdefault(family, split)
        if prior != split:
            raise DatasetError(f"family {family!r} crosses splits ({prior}, {split}); this leaks templates")
    return spec


def _split_for_family(dataset_id: str, family: str) -> str:
    bucket = int(hashlib.sha256(f"{dataset_id}\0{family}".encode()).hexdigest()[:8], 16) % 100
    return "train" if bucket < 80 else "validation" if bucket < 90 else "test"


def build_generation_plan(spec: dict[str, Any]) -> list[dict[str, Any]]:
    validate_spec(spec)
    return [
        {
            "id": item["id"],
            "family": item["family"],
            "split": item.get("split") or _split_for_family(spec["dataset_id"], item["family"]),
            "provider": spec["rights"]["provider"],
            "prompt": item["prompt"],
            "asset_stem": item["id"],
            "required_review": "human_visual_and_scientific_review",
            "training_status": "HOLD_until_rights_and_visual_review",
        }
        for item in spec["items"]
    ]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _dhash(image: Image.Image) -> str:
    gray = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(gray.get_flattened_data())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return f"{bits:016x}"


def _inspect_image(path: Path) -> dict[str, Any]:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            fmt = image.format
            width, height = image.size
            mode = image.mode
            fingerprint = _dhash(image)
    except (OSError, UnidentifiedImageError) as exc:
        raise DatasetError(f"invalid image {path}: {exc}") from exc
    if fmt not in ALLOWED_FORMATS:
        raise DatasetError(f"{path}: unsupported image format {fmt}; use PNG, JPEG, or WEBP")
    if min(width, height) < 64:
        raise DatasetError(f"{path}: image is too small ({width}x{height}); minimum side is 64")
    return {
        "sha256": _sha256(path),
        "dhash64": fingerprint,
        "format": fmt,
        "mode": mode,
        "width": width,
        "height": height,
    }


def _resolve_image(images_dir: Path, name: str) -> Path:
    rel = Path(_require_text(name, "review.image"))
    if rel.is_absolute() or ".." in rel.parts:
        raise DatasetError(f"review image must be a safe relative path: {name!r}")
    root = images_dir.resolve()
    result = (root / rel).resolve()
    if root != result and root not in result.parents:
        raise DatasetError(f"review image escapes images directory: {name!r}")
    if not result.is_file():
        raise DatasetError(f"reviewed image does not exist: {result}")
    return result


def _review_gate(rights: dict[str, Any], review: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons = []
    if rights.get("license_status") != "verified":
        reasons.append("generated_output_license_unverified")
    if not rights.get("training_use_authorized"):
        reasons.append("dataset_rights_not_authorized")
    if not review.get("training_use_authorized"):
        reasons.append("asset_rights_not_authorized")
    visual = review.get("visual_review")
    if not isinstance(visual, dict) or visual.get("status") != "approved":
        reasons.append("visual_review_not_approved")
    elif not str(visual.get("reviewer", "")).strip():
        reasons.append("visual_reviewer_missing")
    if not str(review.get("output_license_basis", "")).strip():
        reasons.append("output_license_basis_missing")
    return not reasons, reasons


def _messages(image_path: str, instruction: str, answer: str) -> list[dict[str, Any]]:
    return [
        {
            "role": "user",
            "content": [
                {"type": "image", "path": image_path},
                {"type": "text", "text": instruction},
            ],
        },
        {"role": "assistant", "content": [{"type": "text", "text": answer}]},
    ]


def _examples(item: dict[str, Any], image_path: Path, split: str, provenance: dict[str, Any]) -> Iterable[dict[str, Any]]:
    target = item["target"]
    shared = {
        "schema": "clay.multimodal.example.v1",
        "item_id": item["id"],
        "family": item["family"],
        "split": split,
        "image": str(image_path),
        "provenance": provenance,
        "tongue_receipt_id": item["id"],
    }
    tasks = [
        (
            "caption",
            "Describe the visible scientific diagram precisely. Name only structures or processes visible in the image.",
            target["canonical_caption"],
        ),
        (
            "scene_graph",
            "Return a compact JSON scene graph with keys entities and relations. Do not add unobserved objects.",
            json.dumps(
                {"entities": target["entities"], "relations": target["relations"]},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ),
        ),
    ]
    tasks.extend(("vqa", question["question"], question["answer"]) for question in item.get("questions", []))
    for index, (task, instruction, answer) in enumerate(tasks):
        record = dict(shared)
        record.update(
            {
                "record_id": f"{split}:{item['id']}:{task}:{index}",
                "task": task,
                "messages": _messages(str(image_path), instruction, answer),
            }
        )
        yield record


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    return count


def build_dataset(
    spec: dict[str, Any],
    reviews: dict[str, Any],
    images_dir: str | Path,
    output_dir: str | Path,
    *,
    with_tongues: bool = False,
    loom_root: str | Path = r"C:\dev\loom",
) -> dict[str, Any]:
    """Build held and trainable records; only fully authorized, approved assets enter splits."""

    validate_spec(spec)
    if reviews.get("schema_version") != SCHEMA_VERSION:
        raise DatasetError(f"review schema_version must be {SCHEMA_VERSION}")
    if reviews.get("dataset_id") != spec["dataset_id"]:
        raise DatasetError("review dataset_id does not match spec")
    review_items = reviews.get("items")
    if not isinstance(review_items, dict):
        raise DatasetError("reviews.items must be an object keyed by item id")

    image_root = Path(images_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    records: dict[str, list[dict[str, Any]]] = {name: [] for name in ALLOWED_SPLITS}
    held: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    seen_sha: dict[str, str] = {}
    seen_dhash: dict[str, tuple[str, str]] = {}
    warnings: list[str] = []

    for item in spec["items"]:
        review = review_items.get(item["id"])
        if not isinstance(review, dict):
            held.append({"item_id": item["id"], "reasons": ["review_missing"]})
            continue
        image_path = _resolve_image(image_root, review.get("image", ""))
        image_info = _inspect_image(image_path)
        prior_id = seen_sha.setdefault(image_info["sha256"], item["id"])
        if prior_id != item["id"]:
            raise DatasetError(f"exact duplicate image shared by {prior_id} and {item['id']}")
        split = item.get("split") or _split_for_family(spec["dataset_id"], item["family"])
        prior_near = seen_dhash.setdefault(image_info["dhash64"], (item["id"], split))
        if prior_near[0] != item["id"] and prior_near[1] != split:
            raise DatasetError(f"perceptual duplicate crosses splits: {prior_near[0]} and {item['id']}")

        eligible, reasons = _review_gate(spec["rights"], review)
        provenance = {
            "provider": spec["rights"]["provider"],
            "terms_url": spec["rights"]["terms_url"],
            "generated_output_license": spec["rights"]["generated_output_license"],
            "output_license_basis": review.get("output_license_basis", ""),
            "source_url": review.get("source_url", ""),
            "generated_at": review.get("generated_at", ""),
            "visual_reviewer": (review.get("visual_review") or {}).get("reviewer", ""),
            "image": image_info,
        }
        if not eligible:
            held.append({"item_id": item["id"], "image": str(image_path), "reasons": reasons})
            continue

        semantic_target = {
            "id": item["id"],
            "caption": item["target"]["canonical_caption"],
            "entities": item["target"]["entities"],
            "relations": item["target"]["relations"],
        }
        if with_tongues:
            try:
                receipt = make_receipt(semantic_target, loom_root=loom_root)
            except TongueBridgeError as exc:
                raise DatasetError(f"{item['id']}: Tongues receipt failed closed: {exc}") from exc
            receipts.append({"item_id": item["id"], "receipt": receipt})
        records[split].extend(_examples(item, image_path, split, provenance))

    counts = {split: _write_jsonl(out / f"{split}.jsonl", rows) for split, rows in records.items()}
    counts["held"] = _write_jsonl(out / "held.jsonl", held)
    counts["tongue_receipts"] = _write_jsonl(out / "tongue_receipts.jsonl", receipts)
    receipt = {
        "schema": "acadraw.clay.vision.build_receipt.v1",
        "dataset_id": spec["dataset_id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "gate": "PASS" if sum(counts[s] for s in ALLOWED_SPLITS) > 0 and counts["held"] == 0 else "HOLD",
        "counts": counts,
        "task_counts": dict(Counter(row["task"] for rows in records.values() for row in rows)),
        "warnings": warnings,
        "tongues_enabled": with_tongues,
        "principle": "prompt claims become targets only after independent human visual/scientific review",
    }
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt
