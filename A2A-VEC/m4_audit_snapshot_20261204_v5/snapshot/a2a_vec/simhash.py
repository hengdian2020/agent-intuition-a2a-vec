"""Deterministic 64-bit 2-gram SimHash and Hamming distance (Python 3.9.6 stdlib)."""

import hashlib
import re


def compute_simhash(text: str, ngram_size: int = 2) -> str:
    cleaned = re.sub(r"\s+", "", text.lower())
    if not cleaned:
        return "0x0000000000000000"

    if len(cleaned) <= ngram_size:
        tokens = [cleaned]
    else:
        tokens = [
            cleaned[i : i + ngram_size]
            for i in range(len(cleaned) - ngram_size + 1)
        ]

    v = [0] * 64
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, byteorder="big", signed=False)
        for i in range(64):
            v[i] += 1 if (h & (1 << i)) else -1

    fingerprint = 0
    for i in range(64):
        if v[i] > 0:
            fingerprint |= 1 << i

    return f"0x{fingerprint:016X}"


def hamming_distance(lsh_a: str, lsh_b: str) -> int:
    return bin(int(lsh_a, 16) ^ int(lsh_b, 16)).count("1")


def normalize_text(text: str) -> str:
    """E4 L3 canonical text form: NFKC, lowercase, strip whitespace & punctuation."""
    import unicodedata

    norm = unicodedata.normalize("NFKC", text).lower()
    norm = re.sub(r"[\s\W_]+", "", norm)
    return norm
