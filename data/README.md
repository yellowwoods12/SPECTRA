# data/

Data files are **not** tracked in git — they ship as assets on the GitHub
release (sizes exceed git's per-file limits). Fetch them with:

```bash
bash scripts/download_data.sh
```

or download the release assets manually into this directory, then run
`python scripts/reassemble_embeddings.py` and `python scripts/verify_release.py`.

Expected contents after download:

| file | size |
|---|---:|
| `users.parquet` | 0.95 MB |
| `events.parquet` | 204 MB |
| `items.parquet` | 38 MB |
| `product_embeddings.npy` | 2.98 GB (reassembled from `.part1` + `.part2`) |
| `verification.json` | 2.4 KB |
| `SHA256SUMS.txt` | — |
