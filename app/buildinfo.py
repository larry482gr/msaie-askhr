"""What is running, for /health and for evaluation evidence: commit, model and retrieval configuration.

Nothing secret: no keys, no URLs. Render sets RENDER_GIT_COMMIT at run time, so the deployed commit can be verified
instead of assumed (the evaluation records it, and the post-deploy smoke test waits for it).
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Optional

_COMMIT_VARS = ("RENDER_GIT_COMMIT", "GIT_COMMIT", "COMMIT_SHA", "GITHUB_SHA")
_HEX = re.compile(r"^[0-9a-fA-F]{7,40}$")


def commit() -> str:
    """Seven-character commit id, or "unknown"."""
    for name in _COMMIT_VARS:
        value = (os.environ.get(name) or "").strip()
        if _HEX.match(value):
            return value[:7].lower()
    return "unknown"


def build_info(settings: Any = None, model: Optional[str] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"commit": commit()}
    if settings is None:
        return out
    out["model"] = model
    out["llm_mode"] = settings.llm_mode
    out["retrieval"] = {
        "chunking": settings.chunking_strategy, "chunk_size": settings.chunk_size, "chunk_overlap": settings.chunk_overlap,
        "top_k": settings.top_k, "min_score": settings.min_score, "embedder": settings.embedder,
        "embedding_model": settings.embedding_model,
    }
    return out
