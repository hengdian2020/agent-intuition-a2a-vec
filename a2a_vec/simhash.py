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

    # Each plane stores one binary digit of 64 independent population counts.
    # A ripple-carry step adds a whole token without a Python loop over bits.
    planes = [0] * len(tokens).bit_length()
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        carry = int.from_bytes(digest, "big")
        i = 0
        while carry:
            carry, planes[i] = carry & planes[i], carry ^ planes[i]
            i += 1

    # Compare from low to high. At the first more significant differing bit,
    # that digit determines the result. Ties remain zero.
    half = len(tokens) // 2
    fingerprint = 0
    for i, bits in enumerate(planes):
        if half >> i & 1:
            fingerprint &= bits
        else:
            fingerprint |= bits

    return f"0x{fingerprint:016X}"


def hamming_distance(lsh_a: str, lsh_b: str) -> int:
    return bin(int(lsh_a, 16) ^ int(lsh_b, 16)).count("1")


def normalize_text(text: str) -> str:
    """E4 L3 canonical text form: NFKC, lowercase, strip whitespace & punctuation."""
    import unicodedata

    norm = unicodedata.normalize("NFKC", text).lower()
    norm = re.sub(r"[\s\W_]+", "", norm)
    return norm


def batch_neighbors(fingerprints, radii, queries):
    """Yield ordered matching indices. Inputs are 64-bit integers, radii 0..64.

    Each bit position in a Python integer represents one candidate. Transpose
    once, then add 64 equality bits plus r for every candidate in parallel.
    A column matches iff its sum reaches 64, i.e. 64 - distance + r >= 64.
    """
    if (len(fingerprints) < 64 or len(queries) < 4
            or any(not 0 <= q < 1 << 64 for q in fingerprints + queries)
            or any(type(r) is not int or not 0 <= r <= 64 for r in radii)):
        for query in queries:
            yield [i for i, h in enumerate(fingerprints) if bin(query ^ h).count("1") <= radii[i]]
        return

    def planes(values, width):
        pattern = f"0{width}b"
        rows = "".join(format(x, pattern) for x in values)
        return [int(rows[i::width], 2) for i in range(width - 1, -1, -1)]

    hashes = planes(fingerprints, 64)
    radius = planes(radii, 7)
    mask = (1 << len(fingerprints)) - 1
    for query in queries:
        terms = [bits if query >> i & 1 else bits ^ mask for i, bits in enumerate(hashes)]
        for digit in radius[:6]:
            terms.append(digit)
            carry = []
            # Three one-bit terms become one bit plus a carry of twice its weight.
            while len(terms) >= 3:
                a, b, c = terms.pop(), terms.pop(), terms.pop()
                ab = a ^ b
                terms.append(ab ^ c)
                carry.append((a & b) | (ab & c))
            if len(terms) == 2:
                carry.append(terms[0] & terms[1])
            terms = carry
        # At most 64+63 after ignoring radius bit 6. A radius of 64 always hits.
        hits = radius[6] | terms[0]
        result = []
        while hits:
            bit = hits.bit_length() - 1
            result.append(len(fingerprints) - 1 - bit)
            hits ^= 1 << bit
        yield result
