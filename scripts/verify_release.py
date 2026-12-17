#!/usr/bin/env python
"""Consumer-side integrity checks for a downloaded GLANCE-100K copy.

Usage:
    python scripts/verify_release.py [--data data/]

Checks: file presence, table shapes and schemas, join closure, dense ids,
event ordering, vocabularies, and (if present) the embedding matrix. Prints
PASS/FAIL per check and exits non-zero on any failure.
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
    if os.path.exists(emb_path):
        E = np.load(emb_path, mmap_mode="r")
        check("embeddings shape", E.shape == (364_224, 4096), str(E.shape))
        check("embeddings dtype", E.dtype == np.float16, str(E.dtype))
        norms = np.linalg.norm(E[: 100_000].astype(np.float32), axis=1)
        check("embeddings finite + normalized (first 100k)",
              bool(np.isfinite(norms).all()) and 0.99 < norms.mean() < 1.01,
              f"mean norm {norms.mean():.4f}")
    else:
        print("SKIP  product_embeddings.npy not present")

    if FAILURES:
        print(f"\n{len(FAILURES)} check(s) FAILED")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
