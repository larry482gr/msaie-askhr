"""Environment-driven configuration (SRS EIR-4, NFR-9: secrets live in env vars only)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Mapping, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]

CHUNKING_STRATEGIES = ("section", "plain")
EMBEDDERS = ("huggingface", "onnx", "hashing")

# SRS SC-5: the one permitted embedding model.
DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# Metadata filter categories (SRS FR-10). Keyed by policy document ID.
DEFAULT_CATEGORIES = {
    "POL-001": "pto",
    "POL-002": "remote_work",
    "POL-003": "international_work_tax",
    "POL-004": "information_security",
    "POL-005": "benefits",
    "POL-006": "approvals",
}


class ConfigError(ValueError):
    """Raised when an environment variable or override has an invalid value."""


def _effort(value: object) -> str:
    v = str(value or "").strip().lower()
    if v not in ("", "minimal", "low", "medium", "high"):
        raise ConfigError("LLM_REASONING_EFFORT must be empty, minimal, low, medium or high")
    return v


def _int(raw: Mapping[str, object], key: str, lo: int, hi: int) -> int:
    try:
        value = int(raw[key])  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise ConfigError(f"{key} must be an integer, got {raw[key]!r}") from None
    if not lo <= value <= hi:
        raise ConfigError(f"{key} must be between {lo} and {hi}, got {value}")
    return value


def _float(raw: Mapping[str, object], key: str, lo: float, hi: float) -> float:
    try:
        value = float(raw[key])  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise ConfigError(f"{key} must be a number, got {raw[key]!r}") from None
    if not lo <= value <= hi:
        raise ConfigError(f"{key} must be between {lo} and {hi}, got {value}")
    return value


def _path(value: object) -> Path:
    p = Path(str(value)).expanduser()
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


@dataclass(frozen=True)
class Settings:
    policy_dir: Path
    mock_data_dir: Path
    chroma_dir: Path
    collection: str
    embedder: str
    embedding_model: str
    chunking_strategy: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    min_score: float
    simulation_date: date
    openrouter_base_url: str
    openrouter_model: str
    llm_timeout_s: float
    llm_budget_s: float = 45.0
    llm_max_tokens: int = 4000
    llm_reasoning_effort: str = ""
    llm_mode: str = "auto"           # "off" = never call the model (templates only): quota-free, reproducible runs
    openrouter_api_key: str = field(default="", repr=False)  # never printed

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None, **overrides: object) -> "Settings":
        """Build settings from environment variables (and a local .env file).

        Keyword overrides (e.g. chunk_size=500) win over the environment; None is ignored.
        Pass env={} in tests to avoid reading the real environment or .env.
        """
        if env is None:
            try:
                from dotenv import load_dotenv

                load_dotenv(REPO_ROOT / ".env", override=False)
            except ImportError:
                pass
            env = os.environ

        raw: dict = {
            "policy_dir": env.get("POLICY_DIR", "hr_policies"),
            "mock_data_dir": env.get("MOCK_DATA_DIR", "mock_data"),
            "chroma_dir": env.get("CHROMA_DIR", ".chroma"),
            "collection": env.get("CHROMA_COLLECTION", ""),
            "embedder": env.get("EMBEDDER", "huggingface"),
            "embedding_model": env.get("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
            "chunking_strategy": env.get("CHUNKING_STRATEGY", "section"),
            "chunk_size": env.get("CHUNK_SIZE", "800"),
            "chunk_overlap": env.get("CHUNK_OVERLAP", "100"),
            "top_k": env.get("TOP_K", "6"),
            "min_score": env.get("MIN_SCORE", "0.30"),
            "simulation_date": env.get("SIMULATION_DATE", "2026-11-01"),
            "openrouter_base_url": env.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            "openrouter_model": env.get("OPENROUTER_MODEL", ""),
            "llm_timeout_s": env.get("LLM_TIMEOUT_S", "60"),
            "llm_budget_s": env.get("LLM_BUDGET_S", "45"),
            "llm_max_tokens": env.get("LLM_MAX_TOKENS", "4000"),
            "llm_reasoning_effort": env.get("LLM_REASONING_EFFORT", ""),
            "llm_mode": env.get("LLM_MODE", "auto"),
            "openrouter_api_key": env.get("OPENROUTER_API_KEY", ""),
        }
        raw.update({k: v for k, v in overrides.items() if v is not None})

        if raw["chunking_strategy"] not in CHUNKING_STRATEGIES:
            raise ConfigError(f"CHUNKING_STRATEGY must be one of {CHUNKING_STRATEGIES}")
        if str(raw["llm_mode"]).strip().lower() not in ("auto", "off"):
            raise ConfigError("LLM_MODE must be auto or off")
        if raw["embedder"] not in EMBEDDERS:
            raise ConfigError(f"EMBEDDER must be one of {EMBEDDERS}")

        chunk_size = _int(raw, "chunk_size", 100, 10_000)
        chunk_overlap = _int(raw, "chunk_overlap", 0, 5_000)
        if chunk_overlap >= chunk_size:
            raise ConfigError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")

        try:
            simulation_date = date.fromisoformat(str(raw["simulation_date"]))
        except ValueError:
            raise ConfigError("SIMULATION_DATE must be an ISO date (YYYY-MM-DD)") from None

        # One collection per chunking configuration so ablations never overwrite each other.
        collection = str(raw["collection"]) or (
            f"hr_policies_{raw['chunking_strategy']}_{chunk_size}_{chunk_overlap}"
        )

        return cls(
            policy_dir=_path(raw["policy_dir"]),
            mock_data_dir=_path(raw["mock_data_dir"]),
            chroma_dir=_path(raw["chroma_dir"]),
            collection=collection,
            embedder=str(raw["embedder"]),
            embedding_model=str(raw["embedding_model"]),
            chunking_strategy=str(raw["chunking_strategy"]),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            top_k=_int(raw, "top_k", 1, 20),
            min_score=_float(raw, "min_score", 0.0, 1.0),
            simulation_date=simulation_date,
            openrouter_base_url=str(raw["openrouter_base_url"]).rstrip("/"),
            openrouter_model=str(raw["openrouter_model"]),
            llm_timeout_s=_float(raw, "llm_timeout_s", 1.0, 600.0),
            llm_budget_s=_float(raw, "llm_budget_s", 1.0, 600.0),
            llm_max_tokens=_int(raw, "llm_max_tokens", 100, 16000),
            llm_reasoning_effort=_effort(raw.get("llm_reasoning_effort")),
            llm_mode=str(raw["llm_mode"]).strip().lower(),
            openrouter_api_key=str(raw["openrouter_api_key"]),
        )
