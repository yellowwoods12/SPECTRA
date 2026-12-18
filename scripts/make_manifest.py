#!/usr/bin/env python3
"""Write MANIFEST.json: every release asset with size, SHA-256 and row count.

Run from the repository root after the data files have been downloaded into
``data/``:

    python scripts/make_manifest.py

The manifest is what ``make check`` reads; the per-asset digests it records are
the same ones listed in ``data/SHA256SUMS.txt``.
"""
import hashlib
import json
import os
import sys

VERSION = "v1.0.0"
DATA = "data"

# name -> (role, row counter).  Row counts are read from the file itself so the
# manifest cannot drift from the data it describes.
ASSETS = [
    ("events.parquet", "events"),
    ("users.parquet", "users"),
    ("items.parquet", "items"),
    ("product_embeddings.npy.part1", "embeddings_part"),
    ("product_embeddings.npy.part2", "embeddings_part"),
    ("verification.json", "checks"),
    ("README.md", "readme"),
    ("SHA256SUMS.txt", "checksums"),
]


def sha256(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def rows_parquet(path):
    import pyarrow.parquet as pq

    return pq.read_metadata(path).num_rows


def rows_npy_part(path):
    import numpy as np

    # mmap so the 1.5 GB part is never read into memory; only the header is
    # touched.
    a = np.load(path, mmap_mode="r")
    return {"shape": list(a.shape), "dtype": str(a.dtype)}


def main():
    files = []
    for name, role in ASSETS:
        path = os.path.join(DATA, name)
        if not os.path.exists(path):
            sys.exit(f"missing {path} — download the release assets first")
        entry = {
            "name": name,
            "role": role,
            "bytes": os.path.getsize(path),
            "sha256": sha256(path),
        }
        if name.endswith(".parquet"):
            entry["rows"] = rows_parquet(path)
        elif ".npy.part" in name:
            entry.update(rows_npy_part(path))
        files.append(entry)

    manifest = {
        "dataset": "SPECTRA",
        "version": VERSION,
        "license": "CC BY 4.0",
        "maintainer": "spectra@glance.com",
        "schema": "see README.md and docs/DATASET_REPORT.md",
        "files": files,
    }
    out = os.path.join(os.path.dirname(DATA) or ".", "MANIFEST.json")
    with open(out, "w") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print(f"wrote {out}  ({len(files)} files)")


if __name__ == "__main__":
    main()
