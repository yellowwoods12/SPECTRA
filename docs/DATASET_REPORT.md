# SPECTRA — dataset report

A public-release dataset for **next-item prediction** (sequential
recommendation) and **cross-visit retrieval**: the garment-feed interactions
and impressions of a sampled cohort of Glance users, with user profile
attributes and product metadata, fully pseudonymized and brand-masked.

**Source.** Internal Glance platform export ("the 100k set"), processed by the
internal prep pipeline: US+IN region guard, window guard, burst deduplication
(redundant rapid-fire events collapse to the strongest action), and resolution
of product variants to catalog parent items. **All direct identifiers are
pseudonymized; personal attributes are bucketed or dropped; brand and retailer
identity is removed from product metadata.**

## 1. Provenance funnel

| stage | rows |
|---|---|
| raw export rows (180-day+ window of sampled users) | 180,723,184 |
| after US+IN region + window guards | 150,983,393 |
| after burst deduplication (the released event stream) | **21,051,433** |
| — interactions (engagements) out | 3,788,954 |
| — impressions (renders) out | 17,262,479 |
| catalog variants in export | 701,727 |
| variants joined to catalog parents | 551,523 |
| eligible catalog garments | 368,855 |
| **items present in events (released)** | **364,224** |

The region/window guard removes 16.5% of source records. Burst consolidation
removes 86.1% of filtered rows, including 87.9% of renders and
51.2% of interactions (3,975,784 interactions and
125,956,176 impressions); **no profile is emptied by
dedup** (all 64,305 input profiles survive). Attribution and
within-session consolidation remove a further 0.04% of consolidated rows.

## 2. Release at a glance

| quantity | value |
|---|---|
| user profiles (`uid`) | 64,305 (48,081 distinct platform users) |
| events | 21,043,410 |
| — interactions | 3,780,931 |
| — impressions | 17,262,479 |
| impressions per interaction | 4.57 |
| sessions (per-profile) | 1,348,254 |
| items | 364,224 |
| product content embeddings | 364,224 × 4096 (Qwen/Qwen3-VL-Embedding-8B) |
| window (UTC) | 2025-09-23 → 2026-09-10 |
| held-out profiles (pre-registered eval split) | 3,312 (5.15%) |

A `uid` is one profile; multiple profiles may correspond to the same platform
user, and the release does not publish which profiles share an account. The
eval split is assigned by the pre-registered hash rule
`crc32(profile) % 100 < 5` **before any modeling** (verified: 0 derivation
mismatches).

## 3. Users (users.parquet)

| statistic | distribution |
|---|---|
| events / profile | mean 327.24, p50 116, p90 677, p99 3276, max 149,428 |
| interactions / profile | mean 58.8, p50 18, p90 122, p99 614, max 37,017 |
| impressions / profile | mean 268.45, p50 95, p90 558, max 123,992 |
| sessions / profile | mean 20.97, p50 3, p90 52, max 1,694 |
| activity level | profiles |
|---|---|
| ≥1 interaction | 56,043 |
| ≥2 interactions (trainable next-item sequences) | 55,214 |
| ≥5 interactions | 48,502 |
| ≥10 interactions | 40,234 |
| no interactions (exposure-only profiles) | 8,262 |

**Region (profile majority):** US 33,712 · IN 30,593.
**Profile attributes** (joined from platform profile tables; coverage is
partial, values are coarse and declared/inferred — see §8):
gender 17.9% (male 6,047 · female 5,482),
age band 14.6% (25-34 2,721 · 35-44 2,563 · 45-54 2,068 · 18-24 1,250 · 55-69 682 · 70+ 73),
body type 20.0% (mid 4,109 · petite 2,252 · curvy 1,828 · lean 1,506 · mid_plus 1,157 · curvy_full 1,128 · muscular 532 · full 247 · plus 70 · stocky 14).
All three attributes are present for 9,357 profiles.

## 4. Events (events.parquet)
One `event_type` column unifies the interaction ladder and impressions:

| event_type | events |
|---|---|
| impression | 17,262,479 |
| tap | 2,104,365 |
| download | 796,765 |
| try_on | 453,400 |
| like | 163,906 |
| save | 133,597 |
| share | 48,293 |
| apply_wallpaper | 38,551 |
| dislike_select | 27,225 |
| unapply_wallpaper | 9,131 |
| unlike | 4,477 |
| un_save | 733 |
| remove | 488 |

Region split of events: US 13,500,351 · IN 7,543,059.
Events per session: mean 15.61,
p50 4, p90 34,
max 4,756.
The events table is deliberately minimal for next-item prediction:
`uid, product_id, event_ts, event_type, session_num, seq, region` (app-UI
placement columns of the raw stream are dropped).

**Interaction cleaning.** A tap on multi-product content is expanded to one
row per product. A *content group* is the set of interaction rows sharing the
same `uid`, `event_ts` and `seq` (the app's tap identifier for one rendered
content card), so the grouping key is recoverable from the shipped columns
without extra fields: 1,280,451 groups carry more than one row and cover
3,542,486 of the 3,780,931 interaction rows, while the remaining 238,445
interaction rows are singletons, i.e. direct single-product actions (counts
are for the shipped, post-cleaning table).

Two rules then apply: (1) when the same session also logs a later
direct single-product interaction with one of the expanded products, the whole
content group is dropped — the direct interaction is the real signal. This is
rare: 264 groups
(0.021% of
content groups) — the platform essentially never logs a follow-up direct
product tap, so the content expansion remains the engagement record.
(2) Same-product interactions within one session collapse to the strongest
type (save > try_on > like > share > download > apply_wallpaper > tap):
7357 redundant rows
dropped. Interactions after cleaning:
3,780,931.

### Temporal coverage (UTC month)

Activity ramps from 2025-12: the window formally starts 2025-09-23, but the
sampled cohort's events are effectively all from 2025-12 onward (the first
three months hold 643 events across 82 profiles).

| month | events | interactions | active profiles |
|---|---|---|---|
| 2025-09 | 2 | 0 | 1 |
| 2025-10 | 28 | 6 | 4 |
| 2025-11 | 613 | 104 | 77 |
| 2025-12 | 123,397 | 24,482 | 871 |
| 2026-01 | 358,650 | 73,064 | 2,598 |
| 2026-02 | 1,257,952 | 255,529 | 7,057 |
| 2026-03 | 2,089,818 | 399,096 | 12,055 |
| 2026-04 | 2,107,740 | 370,317 | 11,209 |
| 2026-05 | 2,879,157 | 525,995 | 14,377 |
| 2026-06 | 3,538,909 | 614,796 | 16,235 |
| 2026-07 | 4,138,209 | 689,107 | 18,326 |
| 2026-08 | 3,668,008 | 655,510 | 17,807 |
| 2026-09 | 880,927 | 172,925 | 10,470 |

## 5. Items (items.parquet)

Events per item: mean 57.78,
p50 10, p90 108,
p99 817, max 34,245.
Popularity is long-tailed: the top 1% of items hold 31.5%
of events; the top 10% hold 72.6%.
Items with ≥1 interaction: 360,811
(impression-only: 3,413).

Metadata coverage: name 99.96%
(null = fully scrubbed), color 96.15%,
description 100.0%,
material 81.25%.
After trimming and case-folding, `color` contains
38,398 distinct labels
(42,549 before normalization), including
spelling variants and compound values.
Category: 34 readable labels derived deterministically
from the item name (garment taxonomy; `Other` = 6.81%
— the source catalog has no readable category field, only an opaque code).
Gender: female 226,605 · male 135,138 · unisex 1,834 · NA 548 · kids 99.
Currency: USD 240,512 · INR 123,553 · MXN 154 · JPY 5. Price (native currency): USD
mean 152.61 · median 74.24 · p90 249.0 · n 240,512; INR mean 1,501.09 · median 1,169.0 · p90 2,999.0 · n 123,553.
Top categories by item count: Tops 37,797 · Shirts 35,863 · Trousers & Pants 32,698 · Dresses 31,704 · T-Shirts 31,156 · Other 24,795 · Jackets 19,065 · Sweaters 18,118 · Accessories 15,654 · Jeans 11,047 · Hoodies & Sweatshirts 10,043 · Sandals 9,652 · Skirts 9,464 · Sneakers 8,793 · Flats 8,729.
Top categories by events: Shirts 2,946,569 · Trousers & Pants 2,484,263 · T-Shirts 1,933,285 · Tops 1,683,397 · Sweaters 1,518,323 · Jackets 1,496,601 · Other 1,460,938 · Dresses 1,254,413 · Blazers 742,886 · Accessories 732,206 · Jeans 707,745 · Watches 456,459 · Hoodies & Sweatshirts 402,536 · Flats 384,234 · Coats 338,904.

## 6. Product content embeddings (product_embeddings.npy)

The release ships one precomputed content vector per product, so cold-start,
content-based retrieval and multimodal-fusion baselines run without the (unreleased)
raw images.

- **Model**: Qwen/Qwen3-VL-Embedding-8B (vision-language transformer); one vector per product.
- **Input**: the product image (≤ 512×512 px, ≈ 334 vision tokens) alongside a
  prompt built from exactly the released metadata fields (name, category,
  color, material, price+currency, gender, description — brand-scrubbed; the
  brand field is never an input). All 364,224 vectors were computed
  **with** the product image (no text-only fallback).
- **Vector**: last-layer hidden state at the final prompt token (left padding),
  L2-normalized, float16 — shape (364,224, 4096), 2.98 GB;
  row `i` ↔ `product_id = i+1` (same order as `items.parquet`).
- **Quality**: norms 1.0000 ± 0.0002 (min 0.9998),
  all finite, 0 degenerate rows; coverage of `items.parquet`
  is 100%.

**Disclosures.** (1) Vectors embed the released text plus the raw product
image; product photos can carry visual brand marks (logos), so the terms of
use prohibit inversion or item re-identification beyond the released
attributes. (2) The images come from the training-time catalogue snapshot: for
~9% of products the pictured colourway may differ from the released `color`
field (product identity matches; the text side of the prompt is exactly the
released metadata).

## 7. Next-item prediction properties

- 85.9% of profiles have ≥2
  interactions (a trainable sequence); ≥5: 75.4%;
  ≥10: 62.6%.
- **Repeat consumption**: 17.6%
  of interactions are on an item the profile already engaged with earlier
  (665,335 of 3,780,931).
- Gaps between consecutive interactions of a profile: median
  0.0 days (bursty —
  most consecutive interactions land the same day), mean
  0.3 days.
- Held-out profiles contribute 188,096
  interactions (evaluation candidates).

## 8. Masking and privacy

| original | treatment |
|---|---|
| user/profile/session UUIDs | replaced: dense `uid` + per-profile `session_num` (cross-profile session linkage destroyed) |
| internal item index | replaced: fresh dense `product_id`; the internal index never ships |
| exact age | bucketed bands; >100 treated as missing |
| location (state/city/zip) | dropped; country-level region (US/IN) kept |
| skin type, hair type, generation | dropped |
| brand, retailer domain, image URLs, opaque category code | dropped from items (category ships as a readable name derived from the item name) |
| app-UI placement (slot_surface/page/card/widget) | dropped from events |
| brand strings inside item name/material/description | scrubbed with the catalog brand lexicon (11,966 brand values, case-folded with spelling variants) + retailer cores, at token boundaries (Aho–Corasick + lookaround regex, run to a fixpoint); function/fabric words that double as brand values ("and", "blend", "solid", …) are scrubbed only when they are the item's own brand |
| product images | never shipped as files; released only as content vectors (`product_embeddings.npy`, computed from the released masked metadata + the image) |

Post-build verification (`data/verification.json`):
{
  "shape": {
    "users_rows": 64305,
    "events_rows": 21043410,
    "items_rows": 364224,
    "product_id_dense_1_to_N": true,
    "events_columns": [
      "uid",
      "product_id",
      "event_ts",
      "event_type",
      "session_num",
      "seq",
      "region"
    ],
    "no_slot_columns": true,
    "event_join_closed": true,
    "event_types": [
      "apply_wallpaper",
      "dislike_select",
      "download",
      "impression",
      "like",
      "remove",
      "save",
      "share",
      "tap",
      "try_on",
      "un_save",
      "unapply_wallpaper",
      "unlike"
    ],
    "category_values": 34,
    "category_other_pct": 6.81,
    "material_coverage_pct": 81.3,
    "description_coverage_pct": 100.0
  },
  "interaction_cleaning": {
    "rule1_content_groups_dropped": 264,
    "rule1_rows_dropped": 666,
    "rule1_share_of_content_groups_pct": 0.021,
    "rule2_same_item_rows_dropped": 7357,
    "interactions_before": 3788954,
    "interactions_after": 3780931,
    "strength_ladder": "save>try_on>like>share>download>apply_wallpaper>tap"
  },
  "text_fields_brand_scan": {
    "name": 0,
    "material": 0,
    "description": 0,
    "examples": []
  },
  "uuid_scan": {
    "hits": 0,
    "pass": true
  },
  "embeddings": {
    "file": "product_embeddings.npy",
    "model": "Qwen/Qwen3-VL-Embedding-8B",
    "dim": 4096,
    "dtype": "float16",
    "rows": 364224,
    "row_order": "row i <-> product_id i+1, same order as items.parquet",
    "pooling": "last-layer hidden state at the last token (left padding), L2-normalized at compute time",
    "inputs": "the RELEASED masked metadata (name, category, color, material, price+currency, gender, description \u2014 brand-scrubbed, no brand field) + the product image (max 512x512 px) from the internal catalogue",
    "rows_with_image": 364224,
    "norm_mean": 1.0,
    "norm_min": 0.9998,
    "norm_max": 1.0002,
    "zero_rows": 0,
    "all_finite": true,
    "coverage_of_items": 1.0,
    "source": "recomputed 2026-12-16 on GPU 0 by embed_released_v2.py (see vl4096_released/ and embed_released_v2.log); supersedes the snapshot vectors computed from unmasked internal metadata (brand included)",
    "image_colourway_note": "images come from the training-time catalogue; for ~9% of products the pictured colourway may differ from the released colour field (product identity matches)"
  }
}

## 9. Limitations

1. Behavioral data is Glance lock-screen/home feed context (US + IN only) — not
   general e-commerce.
2. Item metadata is a snapshot; `category` is derived from the item name by a
   deterministic garment taxonomy (the source catalog has no readable category
   names), so ~7% of items are `Other` and borderline garments can be
   mis-binned.
3. No evaluation *labels* ship: the pre-registered 5% held-out profile split is
   the intended evaluation protocol.
4. Attribute coverage is partial by design (we never infer attributes that are
   absent; nulls are informative).
5. The content embeddings use the released text plus images from the
   training-time catalogue; for ~9% of products the pictured colourway may
   differ from the released `color` field, and image-derived structure (e.g.
   visible logos) may survive in the vectors — release terms prohibit
   embedding inversion.

## 10. License and terms of use

Released under the Creative Commons Attribution 4.0 International (CC BY 4.0)
license: share and adapt freely, including commercially, with attribution.
Independent of the license, the release terms ask that you do not attempt to
re-identify any user or profile, attempt to invert the released embeddings, or
redistribute derived user-level data.
