#!/usr/bin/env python
"""Quickstart for GLANCE-100K.

Loads the three tables, builds per-profile interaction sequences for
next-item prediction, and demonstrates the recommended leave-one-out split
(train / validation / test) plus the pre-registered held-out profile split.

Usage:
    python scripts/quickstart.py [--data data/]

Only needs pandas + numpy. Expected runtime: ~1 minute.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data",
                    help="directory with users/events/items.parquet "
                         "(+ product_embeddings.npy if present)")
    args = ap.parse_args()

    users = pd.read_parquet(f"{args.data}/users.parquet")
    events = pd.read_parquet(f"{args.data}/events.parquet")
    items = pd.read_parquet(f"{args.data}/items.parquet")
    print(f"users {len(users):,}  events {len(events):,}  items {len(items):,}")

    # --- interaction stream (impressions are renders, not feedback) --------
    intr = events[events.event_type != "impression"].sort_values(
        ["uid", "event_ts", "seq"])
    seq = intr.groupby("uid")["product_id"].agg(list)
    print(f"profiles with >=1 interaction: {len(seq):,} "
          f"(median length {int(seq.str.len().median())}, "
          f"p90 {int(seq.str.len().quantile(0.9))})")

    # --- recommended split ---------------------------------------------------
    # Chronological leave-one-out per profile: last interaction -> test,
    # second-to-last -> validation, rest -> train. Profiles with <2
    # interactions contribute nothing to test.
    def split(s):
        if len(s) < 2:
            return s, [], []
        if len(s) < 3:
            return s[:-1], [], s[-1:]
        return s[:-2], s[-2:-1], s[-1:]

    parts = seq.apply(split)
    train = parts.apply(lambda t: t[0])
    val = parts.apply(lambda t: t[1])
    test = parts.apply(lambda t: t[2])
    n_test = int(test.str.len().gt(0).sum())
    print(f"leave-one-out: {n_test:,} profiles with a test item")

    # Pre-registered 5% profile split for a clean held-out evaluation:
    held = users[users.is_heldout]["uid"]
    print(f"pre-registered held-out profiles: {len(held):,}; their test items: "
          f"{int(test.reindex(held).fillna('').str.len().gt(0).sum()):,}")

    # --- example -------------------------------------------------------------
    uid = int(seq.index[0])
    s = seq.loc[uid]
    print(f"\nexample profile uid={uid} (region {users.set_index('uid').loc[uid, 'region']}): "
          f"{len(s)} interactions")
    ex = items.set_index("product_id").loc[s[:5], ["name", "category", "price",
                                                   "currency"]]
    print(ex.to_string(header=False, max_colwidth=44))

    # --- embeddings (optional file) -------------------------------------------
    try:
        E = np.load(f"{args.data}/product_embeddings.npy", mmap_mode="r")
        print(f"\nproduct embeddings: {E.shape} {E.dtype} "
              f"(row i -> product_id i+1; same order as items.parquet)")
        print("cosine sim between the first two items of the example profile: "
              f"{float(E[s[0]-1] @ E[s[1]-1]):.3f}")
    except FileNotFoundError:
        print("\nproduct_embeddings.npy not found (skip embeddings demo)")

    print("\nDONE — see README.md for baseline recipes and the evaluation protocol.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
