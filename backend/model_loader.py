"""Singleton model loader supporting incumbent, LocalResNet-v3, and promoted LocalResNet-v4."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ml.inference import MonsoonPredictor
    from ml.local_resnet_v3.inference import LocalResNetV3Predictor

ROOT_DIR = Path(__file__).resolve().parents[1]
_PREDICTOR: MonsoonPredictor | LocalResNetV3Predictor | None = None
_ACTIVE_VARIANT: str = "incumbent"
_ACTIVE_SHA256: str | None = None
_ACTIVE_MANIFEST: dict[str, Any] | None = None

_VARIANT_ALIASES = {
    "local_resnet_v4": "local_resnet_v4",
    "v4": "local_resnet_v4",
    "local_resnet_v3": "local_resnet_v3",
    "challenger": "local_resnet_v3",
    "v3": "local_resnet_v3",
    "incumbent": "incumbent",
    "clim_res_cnn": "incumbent",
    "baseline": "incumbent",
}


def resolve_variant(variant: str | None = None) -> str:
    env_v = os.environ.get("MONSOONVERSE_MODEL_VARIANT")
    if variant is not None:
        raw = variant.strip().lower()
    elif env_v is not None and env_v.strip():
        raw = env_v.strip().lower()
    else:
        raw = "auto"

    if raw in ("", "default", "auto"):
        # Promoted default when verified LocalResNet-v4 artifacts are present (Protocol A: 65.56/70, 100% warm_ocean, 2/13 stall)
        v4_dir = ROOT_DIR / "artifacts" / "local_resnet_v4"
        if (v4_dir / "model.pt").is_file() and (v4_dir / "norm_stats.json").is_file():
            return "local_resnet_v4"
        v3_dir = ROOT_DIR / "artifacts" / "local_resnet_v3"
        if (v3_dir / "model.pt").is_file() and (v3_dir / "norm_stats.json").is_file():
            return "local_resnet_v3"
        return "incumbent"

    canonical = _VARIANT_ALIASES.get(raw)
    if canonical is None:
        raise ValueError(
            f"Unknown model variant {raw!r}; expected one of: local_resnet_v4, local_resnet_v3, incumbent"
        )
    return canonical


def required_asset_paths(variant: str | None = None) -> list[Path]:
    """Return all required on-disk asset paths for the resolved model variant."""
    v = resolve_variant(variant)
    art = ROOT_DIR / "artifacts"
    if v in ("local_resnet_v4", "local_resnet_v3"):
        mdir = art / v
        return [mdir / "model.pt", mdir / "norm_stats.json", mdir / "static_fields.npz"]
    return [art / "model.pt", art / "stats.json", art / "static_fields.npz", art / "climatology.npz"]


def create_predictor(variant: str | None = None) -> MonsoonPredictor | LocalResNetV3Predictor:
    v = resolve_variant(variant)
    if v in ("local_resnet_v4", "local_resnet_v3"):
        from ml.local_resnet_v3.inference import LocalResNetV3Predictor

        cand_dir = ROOT_DIR / "artifacts" / v
        if (cand_dir / "model.pt").is_file() and (cand_dir / "norm_stats.json").is_file():
            return LocalResNetV3Predictor(artifacts_dir=cand_dir)
        raise FileNotFoundError(f"Requested {v} artifacts not found under {cand_dir}")
    from ml.inference import MonsoonPredictor

    return MonsoonPredictor(artifacts_dir=ROOT_DIR / "artifacts")


def _metadata_paths(variant: str) -> tuple[Path, Path]:
    art = ROOT_DIR / "artifacts"
    if variant in ("local_resnet_v4", "local_resnet_v3"):
        mdir = art / variant
        return mdir / "model.pt", mdir / "manifest.json"
    return art / "model.pt", art / "incumbent_manifest.json"


def load_predictor(variant: str | None = None) -> MonsoonPredictor | LocalResNetV3Predictor:
    """Load configured model weights once at startup."""
    global _PREDICTOR, _ACTIVE_VARIANT, _ACTIVE_SHA256, _ACTIVE_MANIFEST
    requested = resolve_variant(variant)
    if _PREDICTOR is None or (variant is not None and requested != _ACTIVE_VARIANT):
        _PREDICTOR = create_predictor(requested)
        _ACTIVE_VARIANT = requested
        ckpt_p, man_p = _metadata_paths(_ACTIVE_VARIANT)
        _ACTIVE_SHA256 = hashlib.sha256(ckpt_p.read_bytes()).hexdigest() if ckpt_p.is_file() else None
        _ACTIVE_MANIFEST = json.loads(man_p.read_text(encoding="utf-8")) if man_p.is_file() else None
    return _PREDICTOR


def get_model_info() -> dict[str, Any]:
    """Return active model identity, architecture summary, and SHA-256 provenance."""
    torch_runtime_available = True
    runtime_error: str | None = None
    try:
        pred: Any = load_predictor()
    except (OSError, ImportError) as exc:
        torch_runtime_available = False
        runtime_error = str(exc)
        pred = None
        global _ACTIVE_VARIANT, _ACTIVE_SHA256, _ACTIVE_MANIFEST
        _ACTIVE_VARIANT = resolve_variant(None)
        ckpt_p, man_p = _metadata_paths(_ACTIVE_VARIANT)
        _ACTIVE_SHA256 = hashlib.sha256(ckpt_p.read_bytes()).hexdigest() if ckpt_p.is_file() else None
        _ACTIVE_MANIFEST = json.loads(man_p.read_text(encoding="utf-8")) if man_p.is_file() else None

    art = ROOT_DIR / "artifacts"
    challenger_ready = (art / "local_resnet_v4" / "model.pt").is_file() or (art / "local_resnet_v3" / "model.pt").is_file()

    if _ACTIVE_VARIANT == "local_resnet_v4":
        display_name = getattr(pred, "model_name", "MonsoonVerse-LocalResNet-v4")
        arch_summary = "24ch -> stem(64) -> 4x LocalResBlock(dil=[1,2,4,1], init_scale=0.25, no GroupNorm) -> 313,030 params"
    elif _ACTIVE_VARIANT == "local_resnet_v3":
        display_name = getattr(pred, "model_name", "MonsoonVerse-LocalResNet-v3")
        arch_summary = "24ch -> stem(64) -> 4x LocalResBlock(dil=[1,2,2,1], init_scale=0.25, no GroupNorm) -> 313,030 params"
    else:
        display_name = "MonsoonVerse-ClimResCNN"
        arch_summary = "28ch (+6 clim) -> stem(32) -> 5x ResBlock(GroupNorm, SiLU) -> 103,014 params"

    return {
        "active_variant": _ACTIVE_VARIANT,
        "model_name": display_name,
        "architecture_summary": arch_summary,
        "checkpoint_sha256": _ACTIVE_SHA256,
        "challenger_available": challenger_ready,
        "torch_runtime_available": torch_runtime_available,
        "runtime_error": runtime_error,
        "manifest": _ACTIVE_MANIFEST,
    }
