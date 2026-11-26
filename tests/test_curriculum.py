from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from PIL import Image

from acadraw_clay_vision.curriculum import DatasetError, build_dataset, build_generation_plan, validate_spec


def _item(item_id: str = "cell_01", family: str = "biology.cell", split: str = "train") -> dict:
    return {
        "id": item_id,
        "family": family,
        "split": split,
        "prompt": "Draw a labeled cell with a nucleus inside its membrane.",
        "target": {
            "canonical_caption": "A cell with a nucleus inside its membrane.",
            "entities": ["cell membrane", "nucleus"],
            "relations": ["nucleus lies inside cell membrane"],
        },
        "questions": [{"question": "What is inside the membrane?", "answer": "The nucleus."}],
    }


def _spec(*items: dict, authorized: bool = False) -> dict:
    return {
        "schema_version": 1,
        "dataset_id": "test_science_v1",
        "rights": {
            "provider": "AcaDraw",
            "terms_url": "https://www.acadraw.com/terms",
            "generated_output_license": "test fixture license receipt",
            "license_status": "verified" if authorized else "unverified",
            "training_use_authorized": authorized,
        },
        "items": list(items or (_item(),)),
    }


def _review(item_id: str = "cell_01", image: str = "cell.png", authorized: bool = True) -> dict:
    return {
        "schema_version": 1,
        "dataset_id": "test_science_v1",
        "items": {
            item_id: {
                "image": image,
                "source_url": "https://example.invalid/asset",
                "generated_at": "2026-08-20T00:00:00Z",
                "output_license_basis": "test fixture license receipt",
                "training_use_authorized": authorized,
                "visual_review": {"status": "approved", "reviewer": "fixture-reviewer"},
            }
        },
    }


def _image(path: Path, color: tuple[int, int, int] = (30, 100, 190)) -> None:
    Image.new("RGB", (96, 96), color).save(path)


def test_plan_is_held_until_review() -> None:
    rows = build_generation_plan(_spec(_item()))
    assert rows[0]["training_status"].startswith("HOLD")
    assert rows[0]["asset_stem"] == "cell_01"


def test_family_may_not_cross_splits() -> None:
    spec = _spec(_item("cell_01", split="train"), _item("cell_02", split="test"))
    with pytest.raises(DatasetError, match="crosses splits"):
        validate_spec(spec)


def test_unlicensed_asset_never_enters_training_split(tmp_path: Path) -> None:
    images = tmp_path / "images"
    images.mkdir()
    _image(images / "cell.png")
    receipt = build_dataset(_spec(_item(), authorized=False), _review(), images, tmp_path / "out")
    assert receipt["gate"] == "HOLD"
    assert receipt["counts"]["train"] == 0
    assert receipt["counts"]["held"] == 1


def test_unverified_license_stays_held_even_if_authorization_boolean_is_true(tmp_path: Path) -> None:
    images = tmp_path / "images"
    images.mkdir()
    _image(images / "cell.png")
    spec = _spec(_item(), authorized=True)
    spec["rights"]["license_status"] = "unverified"
    receipt = build_dataset(spec, _review(), images, tmp_path / "out")
    assert receipt["gate"] == "HOLD"
    held = (tmp_path / "out" / "held.jsonl").read_text(encoding="utf-8")
    assert "generated_output_license_unverified" in held


def test_authorized_review_builds_caption_graph_and_vqa(tmp_path: Path) -> None:
    images = tmp_path / "images"
    images.mkdir()
    _image(images / "cell.png")
    out = tmp_path / "out"
    receipt = build_dataset(_spec(_item(), authorized=True), _review(), images, out)
    assert receipt["gate"] == "PASS"
    assert receipt["counts"]["train"] == 3
    records = [json.loads(line) for line in (out / "train.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {row["task"] for row in records} == {"caption", "scene_graph", "vqa"}
    assert all(row["provenance"]["image"]["sha256"] for row in records)


def test_exact_duplicate_images_are_rejected(tmp_path: Path) -> None:
    images = tmp_path / "images"
    images.mkdir()
    _image(images / "a.png")
    (images / "b.png").write_bytes((images / "a.png").read_bytes())
    spec = _spec(_item("cell_01", "biology.cell.a"), _item("cell_02", "biology.cell.b"), authorized=True)
    reviews = _review(image="a.png")
    reviews["items"]["cell_02"] = copy.deepcopy(reviews["items"]["cell_01"])
    reviews["items"]["cell_02"]["image"] = "b.png"
    with pytest.raises(DatasetError, match="exact duplicate"):
        build_dataset(spec, reviews, images, tmp_path / "out")


def test_image_path_cannot_escape_root(tmp_path: Path) -> None:
    images = tmp_path / "images"
    images.mkdir()
    _image(tmp_path / "outside.png")
    reviews = _review(image="../outside.png")
    with pytest.raises(DatasetError, match="safe relative path"):
        build_dataset(_spec(_item(), authorized=True), reviews, images, tmp_path / "out")
