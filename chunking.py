from __future__ import annotations

import math

MAX_TOKENS_PER_CHUNK = 400
MAX_OVERLAP_TOKENS = 40


def chunking_config() -> dict:
    return {
        "white_space_config": {
            "max_tokens_per_chunk": MAX_TOKENS_PER_CHUNK,
            "max_overlap_tokens": MAX_OVERLAP_TOKENS,
        }
    }


def estimate_chunks(
    text: str,
    max_tokens: int = MAX_TOKENS_PER_CHUNK,
    overlap: int = MAX_OVERLAP_TOKENS,
) -> int:
    tokens = len(text.split())
    if tokens == 0:
        return 0
    if tokens <= max_tokens:
        return 1
    return 1 + math.ceil((tokens - max_tokens) / (max_tokens - overlap))
