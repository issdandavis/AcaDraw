# AcaDraw -> Clay vision curriculum

This repository now contains an offline builder for scientific-diagram vision data. It does not automate the AcaDraw website, alter Clay's weights, or silently promote generated images to ground truth.

## Why the gate exists

A drawing prompt describes what an image *should* contain. It does not prove what the generated pixels actually contain. A record becomes trainable only when both conditions hold:

1. the account/output license explicitly authorizes this training use; and
2. a named reviewer checks the actual image and approves its scientific content, labels, and arrows.

The AcaDraw terms page says users retain rights to content they submit and grant AcaDraw a license to that submitted content. It does not clearly assign training rights for generated output. Paid-plan text mentions a commercial-use license, but that is not automatically equivalent to model-training permission. The seed spec therefore starts with `license_status: unverified` and stays on `HOLD` even if someone accidentally changes only the authorization boolean.

## Pipeline

```text
science_diagrams_v1.json
        |
        +-- plan --> generation_queue.jsonl --> manually generated/downloaded images
        |
        +-- reviews.template.json --> human scientific + rights review
                                      |
                                      +-- build --> train/validation/test JSONL
                                                   held.jsonl
                                                   build receipt
                                                   Six-Tongues receipts (optional)
```

Run from `C:\dev\AcaDraw`:

```powershell
python -m acadraw_clay_vision.cli check --spec curriculum/science_diagrams_v1.json
python -m acadraw_clay_vision.cli plan --spec curriculum/science_diagrams_v1.json --out build/generation_queue.jsonl
python -m acadraw_clay_vision.cli build --spec curriculum/science_diagrams_v1.json --reviews curriculum/reviews.json --images assets --out build/dataset --tongues
```

Exit code `2` from `build` means the build is structurally valid but the training gate remains on `HOLD`. Exit code `1` means an unsafe or invalid dataset.

## Independent views

Each approved image produces:

- a visible-content caption task;
- a structured scene-graph task;
- focused visual questions;
- an optional receipt from the executable `C:\dev\loom\conlang_gateway.py` path.

The Tongues receipt serializes the semantic target into all six reversible 256-token skins. Each skin carries its canonical 60-degree phase and phi weight. This proves label transport/round-trip integrity; it does **not** verify that a label is true of the image. Pixel truth still comes from review or a separate exact renderer.

## Leakage and corruption controls

- Whole concept/template families stay in one split.
- Exact duplicate images are rejected.
- Perceptual duplicates are rejected if they cross splits.
- Image hashes, dimensions, mode, and format are recorded.
- Paths must remain inside the selected image directory.
- Missing reviews remain held; they are never written into a training split.

## Clay experiment contract

Use the vision data as a new input-access adapter or vision projector while keeping the proven Clay core frozen. Compare at least these equal-budget arms:

1. ordinary RGB input;
2. RGB plus existing luminance rails;
3. RGB plus exact scene-graph targets;
4. RGB plus Tongues receipts;
5. shuffled scene-graph targets;
6. shuffled Tongues labels;
7. size-matched no-intervention baseline.

Use three seeds, disjoint family-level holdouts, pooled standard deviation, and the existing rule that a claim must beat both the size-matched control and the no-intervention baseline by at least `2 x pooled SD`. Tongues and alternate renderings are controls until measurement shows otherwise.
