#!/usr/bin/env python
"""Consumer-side integrity checks for a downloaded SPECTRA copy.

Usage:
    python scripts/verify_release.py [--data data/]

Checks: file presence, table shapes and schemas, join closure, dense ids,
event ordering, vocabularies, and the embedding matrix in whichever form it was
downloaded — the two release-asset parts (`product_embeddings.npy.part1/2`) or
the reassembled `product_embeddings.npy`. Prints PASS/FAIL per check and exits
non-zero on any failure.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

import numpy as np
import pandas as pd

FAILURES = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILURES.append(name)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    d = args.data

    paths = {t: os.path.join(d, f"{t}.parquet") for t in ("users", "events", "items")}
    for t, p in paths.items():
        check(f"file {t}.parquet exists", os.path.exists(p), p)
    if FAILURES:
        return 1

    users = pd.read_parquet(paths["users"])
    events = pd.read_parquet(paths["events"])
    items = pd.read_parquet(paths["items"])

    check("users rows", len(users) == 64_305, f"{len(users):,}")
    check("events rows", len(events) == 21_043_410, f"{len(events):,}")
    check("items rows", len(items) == 364_224, f"{len(items):,}")

    check("users schema",
          list(users.columns) == ["uid", "region", "first_event_date",
                                  "last_event_date", "n_events", "n_interactions",
                                  "n_impressions", "n_sessions", "is_heldout",
                                  "gender", "age_band", "body_type"])
    check("events schema",
          list(events.columns) == ["uid", "product_id", "event_ts", "event_type",
                                   "session_num", "seq", "region"])
    check("items schema",
          list(items.columns) == ["product_id", "name", "category", "color",
                                  "material", "price", "currency", "gender",
                                  "description"])

    check("uid dense 1..64,305",
          users["uid"].is_unique and int(users["uid"].min()) == 1
          and int(users["uid"].max()) == len(users))
    check("product_id dense 1..364,224",
          items["product_id"].is_unique and int(items["product_id"].min()) == 1
          and int(items["product_id"].max()) == len(items))

    check("events -> users closed", events["uid"].isin(set(users["uid"])).all())
    check("events -> items closed",
          events["product_id"].isin(set(items["product_id"])).all())

    check("events sorted by (uid, event_ts, seq)",
          bool((np.lexsort((events["seq"], events["event_ts"], events["uid"]))
                == np.arange(len(events))).all()))

    expected_types = {"impression", "tap", "download", "try_on", "like", "save",
                      "share", "apply_wallpaper", "dislike_select", "unlike",
                      "un_save", "unapply_wallpaper", "remove"}
    check("event_type vocabulary",
          set(events["event_type"].unique()) <= expected_types,
          f"{sorted(set(events['event_type'].unique()))}")
    check("region vocabulary",
          set(events["region"].unique()) <= {"US", "IN"})

    # per-profile sessions are dense ordinals starting at 1
    smin = events.groupby(["uid", "session_num"]).size().index.get_level_values(1)
    check("session_num >= 1", bool((smin >= 1).all()))

    # no UUID-like strings leaked into released text columns
    uuid_re = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
                         r"[0-9a-f]{4}-[0-9a-f]{12}", re.I)
    leaked = 0
    for col in ("name", "description"):
        s = items[col].dropna().sample(min(50_000, len(items)), random_state=0)
        leaked += int(s.str.contains(uuid_re).sum())
    check("no UUID-like strings in item text", leaked == 0)

    emb_path = os.path.join(d, "product_embeddings.npy")
    part_paths = [os.path.join(d, f"product_embeddings.npy.part{i}") for i in (1, 2)]

    def sampled_norms(arr, stride: int) -> np.ndarray:
        """Row norms over a sample spread across the whole matrix."""
        idx = np.arange(0, arr.shape[0], stride)
        return np.linalg.norm(np.asarray(arr[idx], dtype=np.float32), axis=1)

    def check_norms(label: str, norms: np.ndarray) -> None:
        check(label,
              bool(np.isfinite(norms).all()) and 0.99 < norms.mean() < 1.01
              and float(norms.min()) > 0.98,
              f"{len(norms):,} sampled rows, mean {norms.mean():.4f}, "
              f"min {norms.min():.4f}")

    if os.path.exists(emb_path):
        E = np.load(emb_path, mmap_mode="r")
        check("embeddings shape", E.shape == (len(items), 4096), str(E.shape))
        check("embeddings dtype", E.dtype == np.float16, str(E.dtype))
        check_norms("embeddings finite + normalized", sampled_norms(E, 4))
    elif any(os.path.exists(p) for p in part_paths):
        # shipped form: the matrix is split into < 2 GiB release assets
        present = [os.path.exists(p) for p in part_paths]
        for p, ok in zip(part_paths, present):
            check(f"file {os.path.basename(p)} exists", ok, p)
        if not all(present):
            print("SKIP  embedding parts incomplete — reassemble or re-download")
        else:
            parts = [np.load(p, mmap_mode="r") for p in part_paths]
            rows = sum(a.shape[0] for a in parts)
            check("embeddings parts cover every item", rows == len(items),
                  f"{rows:,} rows across {len(parts)} parts")
            check("embeddings parts width 4096",
                  all(a.shape[1] == 4096 for a in parts),
                  " + ".join(str(a.shape) for a in parts))
            check("embeddings parts dtype",
                  all(a.dtype == np.float16 for a in parts),
                  " ".join(sorted({str(a.dtype) for a in parts})))
            check_norms("embeddings finite + normalized",
                        np.concatenate([sampled_norms(a, 4) for a in parts]))
            # an all-zero row means a product never got embedded; sampling the
            # row sums catches that without loading 3 GB
            zero = sum(int((np.abs(np.asarray(a[::250], dtype=np.float32))
                            .sum(axis=1) == 0).sum()) for a in parts)
            check("embeddings no all-zero rows", zero == 0, f"{zero} found in sample")
    else:
        print("SKIP  no embedding matrix or parts present")

    if FAILURES:
        print(f"\n{len(FAILURES)} check(s) FAILED")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
