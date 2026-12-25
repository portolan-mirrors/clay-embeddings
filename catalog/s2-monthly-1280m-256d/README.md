# Clay v1.5 Sentinel-2 monthly embeddings, 1280 m chips, 256 dimensions

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/collection.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

An index of LGND's [Clay v1.5](https://madewithclay.org/) embeddings of Sentinel-2 L2A imagery in
[clay/lgnd-embeddings](https://source.coop/clay/lgnd-embeddings): one embedding per 1280 m Major TOM cell per month, deduplicated from LGND's scene-level embeddings, for 112 months from January 2017 to April 2026. Each embedding is a vector of
256 float32 values for one 1280 m chip of the
[Major TOM](https://arxiv.org/abs/2402.12095) grid. In all, 9,327,031,906 embeddings in
52,565 GeoParquet files (9.60 TB), 2017-01 to 2026-04. The files stay in
LGND's bucket. This catalog adds a stac-geoparquet index per year, with every file's row count,
box and checksum, and density tiles. Read [AGENTS.md](AGENTS.md) before you query.

![Embeddings per month](thumbnail.png)

## What the data is

An embedding is a vector that a neural network computes for a small patch of an image. Patches
that look alike get vectors that are close together, so the vectors support "find more places
like this one" searches and small classifiers without running a model. LGND ran the open
[Clay v1.5](https://clay-foundation.github.io/model/) foundation model over Sentinel-2 L2A scenes from the AWS
`sentinel-cogs` bucket ([LGND's README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)).

| Year | Months | Files | Embeddings | Size | Index |
|---|---|---:|---:|---:|---|
| 2017 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,328 | 1,025,837,645 | 1.06 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2017/items.parquet) |
| 2018 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,847 | 1,103,003,084 | 1.14 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2018/items.parquet) |
| 2019 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,598 | 1,127,315,346 | 1.16 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2019/items.parquet) |
| 2020 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,168 | 828,242,084 | 851.7 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2020/items.parquet) |
| 2021 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 3,488 | 409,338,752 | 422.0 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2021/items.parquet) |
| 2022 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,530 | 1,157,994,921 | 1.19 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2022/items.parquet) |
| 2023 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,171 | 1,133,351,111 | 1.17 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2023/items.parquet) |
| 2024 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,771 | 1,052,795,019 | 1.08 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2024/items.parquet) |
| 2025 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,345 | 1,089,970,528 | 1.12 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2025/items.parquet) |
| 2026 | 01, 02, 03, 04 | 2,319 | 399,183,416 | 409.3 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2026/items.parquet) |

LGND's layout under `clay/lgnd-embeddings/`: `monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=<gh>/year=<YYYY>/month=<MM>/<hash>.parquet`. The spatial partition is a
two-character geohash.

## The embedding files

GeoParquet 1.1, ZSTD, Hilbert-ordered, with a `bbox` covering column (LGND's README and the
files' own footers). The columns:

| Column | Type | Meaning |
|---|---|---|
| `chips_id` | string | Spatio-temporally unique id of the embedding. |
| `cell_id` | string | Spatially unique id of the Major TOM cell: a 32-character hex string. LGND does not say how it is derived, and it is not the Major TOM grid name (such as `433U_1006R`). |
| `rasters_id` | string | LGND's internal id of the source raster. |
| `stac_item_id` | string | Id of the Sentinel-2 L2A scene in Element 84's Earth Search, for example `S2B_13TDE_20240629_0_L2A`. |
| `collection` | string | `sentinel-2-l2a`. |
| `datetime` | timestamp with time zone | Acquisition time of the scene. |
| `embedding` | list<float32> | 256 float32 values, the Clay v1.5 embedding |
| `bbox` | struct<xmin, ymin, xmax, ymax> | Box of the chip, the GeoParquet covering. |
| `geometry` | WKB polygon, OGC:CRS84 | Footprint of the chip. |

DuckDB reads `embedding` as `FLOAT[]`. Cast it to `FLOAT[256]` for the array
functions. The vectors are raw model outputs: use cosine similarity, or normalise first.

## Find and read embeddings

The index says which files cover a place. Files near Boulder, Colorado, in 2026:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2026/items.parquet')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

Then read only the chips you need from the newest month's files. DuckDB uses the `bbox` statistics to skip
row groups:

```sql
SET enable_progress_bar = false;
SELECT cell_id, stac_item_id, datetime, len(embedding) AS dims
FROM read_parquet('https://data.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=9x/year=2026/month=04/383d4d03436e.parquet')
WHERE bbox.xmin > -105.3 AND bbox.xmax < -105.2 AND bbox.ymin > 40.0 AND bbox.ymax < 40.05
LIMIT 5;
```

[AGENTS.md](AGENTS.md) has a similarity search and the join on `cell_id`.

## Styles

| Style | What it shows |
|---|---|
| Embeddings per month (default) | Each partition cell coloured by its embeddings per month (all its rows divided by the months it has files for), in five classes with breaks at 25,000, 80,000, 170,000, 300,000. Cells with more land hold more chips, so the map shows where the embeddings are. |
| Months covered | Each partition cell coloured by the number of months it has files for, with breaks at 22, 45, 67, 90 months. |

## Licence and attribution

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode), per LGND's README: "This product is licensed under CC BY 4.0".
Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## Known limitations

- `cell_id` is a 32-character hex id, not the Major TOM grid name, and LGND does not say how it
  is built. It joins rows of the same chip size within LGND's products, but not to Major TOM's
  own `grid_cell` column. Join to Major TOM by geometry instead.
- Upstream files are linked in place: if LGND replaces one, its `file:checksum` here is stale
  until the next weekly sync.
- LGND's `lgnd-embeddings` also has a `chip_size=2560m/dims=1024` partition (June 2024 and June 2025, 972 files). The 12 of them this mirror sampled hold 256-value vectors and a null `chips_id`, not what the path says, so this catalog leaves it out. The 1024-value 2560 m embeddings are in the [aggregated](../s2-aggregated-2560m-1024d/README.md) and [scene](../s2-scene-2560m-1024d/README.md) collections.
- The `scene-level/` folder of `lgnd-embeddings` is "COMING SOON" in LGND's README and was still being written in December 2026, so it is not indexed.

## Provenance

Built by [`tools/`](https://github.com/portolan-mirrors/clay-embeddings/tree/main/tools) from an anonymous listing of
`s3://us-west-2.opendata.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/`, a HEAD request per file for its
CRC64NVME checksum, and a read of every file's Parquet footer (row count, `bbox` and
`datetime` statistics). A [weekly sync](https://github.com/portolan-mirrors/clay-embeddings/blob/main/.github/workflows/sync.yml) repeats
the listing and rereads only files whose ETag or size changed. Tracking issue:
[portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
