"""AcaDraw-to-Clay scientific vision curriculum tooling."""

from .curriculum import DatasetError, build_dataset, build_generation_plan, validate_spec

__all__ = ["DatasetError", "build_dataset", "build_generation_plan", "validate_spec"]
__version__ = "0.1.0"
