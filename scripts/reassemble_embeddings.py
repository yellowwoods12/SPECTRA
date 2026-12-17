#!/usr/bin/env python
"""Reassemble product_embeddings.npy from its two release-asset parts.

The 2.98 GB float16 matrix is shipped as two ~1.5 GB .npy files (GitHub
release assets are capped at 2 GiB). This concatenates them back into the
single matrix README.md documents:

    row i of product_embeddings.npy  <->  product_id = i + 1

Usage:
    python scripts/reassemble_embeddings.py [--data data/] [--keep-parts]
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--keep-parts", action="store_true")
    args = ap.parse_args()

    out_path = os.path.join(args.data, "product_embeddings.npy")
    if os.path.exists(out_path):
        print(f"{out_path} already exists — nothing to do")
        return 0

    parts = [os.path.join(args.data, f"product_embeddings.npy.part{i}")
             for i in (1, 2)]
    for p in parts:
        if not os.path.exists(p):
            print(f"missing part: {p}", file=sys.stderr)
            return 1

    arrays = [np.load(p) for p in parts]           # ~3 GB peak RAM
    out = np.concatenate(arrays)
    if out.shape != (364_224, 4096) or out.dtype != np.float16:
        print(f"unexpected result {out.shape} {out.dtype}", file=sys.stderr)
        return 1
    np.save(out_path, out)
    print(f"wrote {out_path}  {out.shape} {out.dtype}")
    if not args.keep_parts:
        for p in parts:
            os.remove(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
