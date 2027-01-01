"""Leakage-free split assignment by base_id (Task 1.5).

dev = 40% of base IDs, test = the other 60%. The order comes from a SHA-256
ordering of (salt, id), so it is identical on every machine and Python version
and never changes unless SALT changes.

    python -m src.benchmark.splits          # prints the split sizes
"""
import hashlib
from typing import Iterable

SALT = "ironclad-split-v1"
DEV_FRACTION = 0.40


def _key(base_id: int) -> str:
    return hashlib.sha256(f"{SALT}-{base_id}".encode("utf-8")).hexdigest()


def ordered_ids(ids: Iterable[int]) -> list:
    return sorted(set(int(i) for i in ids), key=_key)


def assign_splits(ids: Iterable[int], dev_fraction: float = DEV_FRACTION) -> dict:
    """Return {base_id: 'dev' | 'test_unseen'} for every id."""
    order = ordered_ids(ids)
    n_dev = round(len(order) * dev_fraction)
    return {bid: ("dev" if k < n_dev else "test_unseen") for k, bid in enumerate(order)}


if __name__ == "__main__":
    s = assign_splits(range(315))
    dev = sum(1 for v in s.values() if v == "dev")
    print(f"total={len(s)} dev={dev} test_unseen={len(s) - dev}")
