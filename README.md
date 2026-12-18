# SPECTRA

**An exposure-aware fashion feed dataset for cross-visit recommendation** —
the garment-feed behavior of 64,305 pseudonymized user profiles on the Glance
lock-screen platform: 21.0M impressions and interactions over 364,224
products, with profile attributes, masked product metadata, and
vision-language product embeddings.

[Download](#download) · [Data description](#whats-inside) · [Baselines](#evaluation-protocol-and-baselines) · [Stats report](docs/DATASET_REPORT.md) · License: [CC BY 4.0](LICENSE)

## Overview

SPECTRA captures how users browse and engage with a garment content feed
on the Glance lock-screen platform (US + India, 2025-09-23 → 2026-09-10).
Unlike e-commerce click logs, these are *content-feed* events: products are
rendered inside multi-product tiles, and engagement is logged per content
card — a logging regime shared by many industrial recommender surfaces but
rare in public datasets.

This repository provides:

- **`users.parquet`** — 64,305 pseudonymized profiles: activity aggregates,
  region, and sparse declared/inferred attributes (gender, age band, body
  type), plus a **pre-registered 5% held-out split**.
- **`events.parquet`** — 21,043,410 timestamped events (impressions +
  interactions) with per-profile session ordinals.
- **`items.parquet`** — 364,224 products: brand-scrubbed name, a single
  readable category, color, material, price, gender, and a generic
  description.
- **`product_embeddings.npy`** — one 4096-d content vector per product from
  `Qwen/Qwen3-VL-Embedding-8B` (product image + the released metadata).
- **`verification.json`** — post-build masking/integrity checks;
  `scripts/verify_release.py` re-runs consumer-side checks on your copy.
- **`MANIFEST.json`** — every release asset with its byte size, SHA-256 digest
  and row count; `make check` verifies a download against it.

All direct identifiers are pseudonymized; personal attributes are bucketed or
dropped; brand and retailer identity is removed from all released text. See
[Provenance & privacy](#provenance--privacy).

## Key statistics

| | |
|---|---:|
| user profiles (`uid`) | 64,305 (48,081 distinct platform users) |
| events | 21,043,410 |
| — interactions (engagements) | 3,780,931 |
| — impressions (renders) | 17,262,479 |
| sessions (per-profile) | 1,348,254 |
| products (`product_id`) | 364,224 |
| window (UTC) | 2025-09-23 → 2026-09-10 |
| regions (profile majority) | US 33,712 · IN 30,593 |
| median profile activity | 3 sessions · 18 interactions · 95 impressions |
| profiles with ≥2 / ≥10 interactions | 85.9% / 62.6% |
| profiles with no interactions (exposure-only) | 8,262 |
| items with no interactions (impression-only) | 3,413 |
| repeat-consumption rate | 17.6% of interactions |
| popularity concentration | top 1% of items hold 31.5% of events; top 10% hold 72.6% |
| held-out profiles (pre-registered) | 3,312 (5.15%) |

The full statistics report (distributions, temporal coverage, per-table
coverage, next-item properties) is in
[docs/DATASET_REPORT.md](docs/DATASET_REPORT.md).

## What's inside

### Files

| file | size | one row per |
|---|---:|---|
| `users.parquet` | 0.95 MB | profile |
| `events.parquet` | 204 MB | event, sorted by `(uid, event_ts, seq)` |
| `items.parquet` | 38 MB | product |
| `product_embeddings.npy` | 2.98 GB | product (4096-d float16; row `i` ↔ `product_id = i+1`) |
| `verification.json` | 2.4 KB | post-build masking checks |

### `users.parquet`

| column | notes |
|---|---|
| `uid` | masked profile id, dense 1..64,305 — join key to `events` |
| `region` | majority country of activity: `US` / `IN` |
| `first_event_date`, `last_event_date` | activity span |
| `n_events`, `n_interactions`, `n_impressions`, `n_sessions` | lifetime counts |
| `is_heldout` | pre-registered evaluation split (hash rule fixed before any modeling) |
| `gender`, `age_band`, `body_type` | coarse declared/inferred attributes; 17.9% / 14.6% / 20.0% coverage (all three present: 9,357 profiles); nulls are informative, never imputed |

### `events.parquet`

| column | notes |
|---|---|
| `uid` | → users |
| `product_id` | → items |
| `event_ts` | epoch seconds (UTC) |
| `event_type` | `impression`, or the engagement: `tap`, `download`, `try_on`, `like`, `save`, `share`, `apply_wallpaper`, `dislike_select`, `unlike`, `un_save`, `unapply_wallpaper`, `remove` |
| `session_num` | 1..K dense ordinal within a profile, ordered by first event |
| `seq` | source ordering of rows within the same second (see note below) |
| `region` | `US` / `IN` |

**Interaction semantics (important).** A tap on a multi-product tile is logged
as one envelope carrying every product in the tile and expanded here to one
row per product — those rows share `(uid, event_ts, seq)`. That triple is the
content-group key: a row whose triple is shared with other rows comes from a
multi-product tile and carries an *expanded* (content-attributed) label; a row
whose triple occurs once is a *direct* single-product action. In the shipped
table 1,280,451 content groups are multi-row and account for 3,542,486
interaction rows (93.7%); the remaining 238,445 interactions (6.3%) are
direct. The platform does not log which product inside a tile was picked, so
derive label provenance from the key instead of assuming item-level clicks:

```python
import numpy as np, pandas as pd
ev   = pd.read_parquet("data/events.parquet")
intr = ev[ev.event_type != "impression"].copy()
size = intr.groupby(["uid", "event_ts", "seq"])["product_id"].transform("size")
intr["provenance"] = np.where(size > 1, "expanded", "direct")
```

Two cleaning rules are applied on top: content groups followed by a direct
single-product interaction in the same session are dropped (264 groups,
0.02%), and same-product interactions within one session collapse to the
strongest type (save > try_on > like > share > download > apply_wallpaper >
tap; 7,357 rows). Consider this property when designing sequence labels (see
[Baselines](#evaluation-protocol-and-baselines)).

### `items.parquet`

| column | notes |
|---|---|
| `product_id` | dense 1..364,224 (fresh id; the internal index never ships) |
| `name` | product title, brand and retailer strings removed |
| `category` | one of 34 readable garment-taxonomy labels derived deterministically from the name (`Other` ≈ 6.8%) |
| `color`, `material`, `price`, `currency`, `gender` | catalog metadata (brand-scrubbed); color 96.15% coverage, material 81.25% coverage |
| `description` | generic catalog description, HTML-stripped and brand-scrubbed |

After trimming and case-folding, `color` contains 38,398 distinct labels
(42,549 before normalization), including spelling variants and compound values.

### `product_embeddings.npy`

One content vector per product, computed with
[Qwen3-VL-Embedding-8B](https://huggingface.co/Qwen/Qwen3-VL-Embedding-8B):
input = the product image (≤ 512×512 px) + a prompt of exactly the released
metadata fields (name, category, color, material, price+currency, gender,
description — brand is never an input). Vector = last-layer hidden state at
the final token (left padding), L2-normalized, float16. Every vector was
computed with the product image; coverage is 100%.

```python
import numpy as np
# after reassembling the two release parts (see Download)
E = np.load("data/product_embeddings.npy", mmap_mode="r")
v = E[41]          # vector for product_id = 42
```

## Why it's useful

- **Sequential recommendation at real scale and sparsity.** 56k interacting
  profiles, median sequence length 23, 364k items, and realistic popularity
  skew — without e-commerce cart bias (the surface is a content feed, not a
  store).
- **Exposure-aware research.** The full impression stream ships alongside
  interactions (4.57 impressions per interaction), enabling position-bias /
  exposure-debiasing and exposure-aware evaluation studies.
- **Content-attributed feedback.** Multi-product-tile engagements are a
  widespread but under-studied logging regime; the dataset preserves it
  explicitly (via a shared `(uid, event_ts, seq)` triple) for work on attribution and
  denoising.
- **Attribute-conditioned personalization.** Coarse profile attributes
  (gender, age band, body type) with deliberately partial coverage support
  research on personalization under sparse user information.
- **Cold start & multimodal methods.** Every product ships with a
  vision-language embedding computed from its image + metadata, so
  content-based and multimodal baselines run without access to raw images.
- **Cross-market behavior.** US and Indian users in one dataset with a
  shared product catalog structure.
- **Clean evaluation.** A pre-registered 5% held-out profile split
  (`is_heldout`) fixed before any modeling.

## Download

The data files are attached to the latest GitHub **release** (they exceed
git's 100 MB file limit, and the embedding matrix is split into two < 2 GiB
parts). Git itself carries only code and docs.

```bash
# everything at once (requires the GitHub CLI):
bash scripts/download_data.sh            # downloads into data/, verifies checksums

# or manually: from the Releases page download
#   users.parquet  events.parquet  items.parquet  verification.json
#   product_embeddings.npy.part1  product_embeddings.npy.part2  SHA256SUMS.txt
# into data/, then:
make check                               # sha256sum -c + scripts/verify_release.py
python scripts/reassemble_embeddings.py  # -> data/product_embeddings.npy
python scripts/verify_release.py         # integrity checks on your copy
```

`make` targets: `check`, `manifest` (rewrite `MANIFEST.json`), `reassemble`,
`quickstart`.

Requirements: `python ≥ 3.9`, `pandas`, `pyarrow`, `numpy`.

## Quickstart

```bash
python scripts/quickstart.py --data data/
```

This prints the headline statistics, builds per-profile interaction
sequences, demonstrates the recommended leave-one-out split, and shows a
sample sequence with item metadata. Expected output:

```
users 64,305  events 21,043,410  items 364,224
profiles with >=1 interaction: 56,043 (median length 23, p90 137)
leave-one-out: 55,214 profiles with a test item
pre-registered held-out profiles: 3,312; their test items: 2,829
...
```

## Evaluation protocol and baselines

**Recommended protocol** (matches the dataset's design):

1. Work on the interaction stream (`event_type != "impression"`), ordered by
   `(uid, event_ts, seq)` per profile.
2. Chronological leave-one-out per profile: last interaction → test,
   second-to-last → validation. For a cleaner community comparison, restrict
   evaluation to the **pre-registered held-out profiles** (`is_heldout`).
3. Metrics: Recall@K / NDCG@K / HR@K (K = 10) computed by **full ranking**
   over all 364,224 products (sampled negatives distort metrics on
   long-tailed catalogs).
4. Decide how to treat content-attributed expansions (rows sharing
   `(uid, event_ts, seq)`): keep as-is (as shipped), collapse to a single item,
   or down-weight. The choice changes Recall noticeably, so state the policy
   you used when reporting numbers.

**Baselines to start from:**

| family | recipe |
|---|---|
| Popularity / recency | global and per-session baselines — strong in this regime |
| GRU4Rec, SASRec, BERT4Rec | standard sequential models on the interaction sequences (e.g. via [RecBole](https://github.com/RUCAIBox/RecBole); map `uid`→user, `product_id`→item) |
| Embedding-initialized SASRec | initialize the item table from `product_embeddings.npy` (project 4096→d) for warm+embedding and cold-item arms |
| Content retrieval | pure similarity ranking over the VLM embeddings (a strong cold-start baseline) |

## Provenance & privacy

Rows come from an internal export of the Glance platform (180.7M raw rows),
processed through region/window guards and burst deduplication, with product
variants resolved to their catalog parent garments (701,727 variants →
364,224 released products). Full funnel and methodology:
[docs/DATASET_REPORT.md](docs/DATASET_REPORT.md).

Masking, summarized:

- **Identifiers.** User/profile/session UUIDs → dense `uid` + per-profile
  `session_num`; internal item index → fresh dense `product_id`. Mappings
  stay internal; cross-profile session linkage is destroyed.
- **Personal attributes.** Exact age → bands; location, skin/hair type,
  generation dropped. Kept attributes are coarse and partially covered.
- **Products.** `brand`, `retailer_domain`, image URLs, and the internal
  category code are dropped; brand strings are scrubbed from all released
  text (verified: 0 standalone brand mentions; 0 UUID-like strings).
- **Embeddings.** Computed from the *released* metadata + product image;
  images themselves never ship. Photos may carry visible brand marks, so we
  ask users not to attempt inversion (see terms below).

Post-build verification lives in `data/verification.json`;
`scripts/verify_release.py` re-checks any downloaded copy.

## Limitations

1. Behavioral context is the Glance lock-screen/home feed (US + IN), not
   general e-commerce.
2. `category` is derived from the item name by a deterministic taxonomy (~7%
   `Other`); the source catalog has no readable category names.
3. Interactions are content-attributed (see above) — item-level click labels
   inside tiles do not exist.
4. For ~9% of products the embedding's input image may picture a different
   colourway than the released `color` field (product identity matches).
5. No evaluation labels ship; the pre-registered held-out profile split is
   the intended protocol.

## Terms of use

Released under the **Creative Commons Attribution 4.0 International
(CC BY 4.0)** license (see [LICENSE](LICENSE)) — you may share and adapt,
including for commercial purposes, with attribution.

Independent of the license, and to protect the people in the data, we ask
that you **do not**: attempt to re-identify any user or profile, attempt to
invert the released embeddings to recover masked brand or item information,
or redistribute derived user-level data.

## Contact

Please open a GitHub issue for bugs, questions, or data access problems.
