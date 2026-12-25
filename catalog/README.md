# Clay v1.5 Sentinel-2 embeddings (LGND)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/catalog.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

A [Portolan](https://www.portolan-sdi.org/) catalog of the [Clay v1.5](https://madewithclay.org/) Sentinel-2
L2A embeddings that [LGND](https://lgnd.ai/) computes and publishes in
[Clay's account](https://source.coop/clay) on Source Cooperative. Each embedding is a vector for
one chip of the [Major TOM](https://arxiv.org/abs/2402.12095) grid. LGND's GeoParquet files stay where they
are. This catalog adds a stac-geoparquet index per year that DuckDB can query, the size, row
count, box and checksum of every file, density maps and documentation. Read
[AGENTS.md](AGENTS.md) before you query.

| Collection | Months | Files | Embeddings | Size | Docs |
|---|---|---:|---:|---:|---|
| [Clay v1.5 Sentinel-2 monthly embeddings, 1280 m chips, 256 dimensions](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/collection.json) | 2017-01 to 2026-04 | 52,565 | 9,327,031,906 | 9.60 TB | [README](s2-monthly-1280m-256d/README.md) · [AGENTS.md](s2-monthly-1280m-256d/AGENTS.md) |
| [Clay v1.5 Sentinel-2 monthly embeddings, 2560 m chips, 1024 dimensions](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/collection.json) | 2024-06 to 2025-06 | 1,021 | 49,785,116 | 196.4 GB | [README](s2-aggregated-2560m-1024d/README.md) · [AGENTS.md](s2-aggregated-2560m-1024d/AGENTS.md) |
| [Clay v1.5 Sentinel-2 scene embeddings, 2560 m chips, 1024 dimensions](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/collection.json) | 2024-06 to 2025-06 | 2,383 | 77,910,487 | 306.8 GB | [README](s2-scene-2560m-1024d/README.md) · [AGENTS.md](s2-scene-2560m-1024d/AGENTS.md) |

## What the data is

An embedding is a vector that a neural network computes for a small patch of an image. Patches
that look alike get vectors that are close together, so the vectors support "find more places
like this one" searches and small classifiers without running a model. LGND ran the open
[Clay v1.5](https://clay-foundation.github.io/model/) foundation model over Sentinel-2 L2A scenes and publishes one or more
GeoParquet files per spatial partition and month (the scene product often splits a partition, so
take every matching row of the index): GeoParquet 1.1, ZSTD, Hilbert-ordered, with a `bbox`
covering column ([LGND's README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)). The columns of every file:

| Column | Type | Meaning |
|---|---|---|
| `chips_id` | string | Spatio-temporally unique id of the embedding. |
| `cell_id` | string | Spatially unique id of the Major TOM cell: a 32-character hex string. LGND does not say how it is derived, and it is not the Major TOM grid name (such as `433U_1006R`). |
| `rasters_id` | string | LGND's internal id of the source raster. |
| `stac_item_id` | string | Id of the Sentinel-2 L2A scene in Element 84's Earth Search, for example `S2B_13TDE_20240629_0_L2A`. |
| `collection` | string | `sentinel-2-l2a`. |
| `datetime` | timestamp with time zone | Acquisition time of the scene. |
| `embedding` | list<float32> | The Clay v1.5 vector: 256 values for 1280 m chips, 1024 for 2560 m chips. |
| `bbox` | struct<xmin, ymin, xmax, ymax> | Box of the chip, the GeoParquet covering. |
| `geometry` | WKB polygon, OGC:CRS84 | Footprint of the chip. |

DuckDB reads `embedding` as `FLOAT[]`. Cast it to the collection's fixed length (256 or 1024)
for the array functions. The vectors are raw model outputs: use cosine similarity, or normalise
first.

## What is not here, and why

- **Major TOM** ([Hugging Face](https://huggingface.co/Major-TOM), CC BY-SA 4.0) is not copied. Its Core image sets
  hold tens of TB. The collections link it for reference.
- In `lgnd-embeddings`' `chip_size=2560m/dims=1024` partition, the 12 files sampled hold
  256-value vectors, not 1024, and no `chips_id`, so it is left out. Its `scene-level/` folder is
  not released yet.
- [Clay v0 embeddings](https://source.coop/clay/clay-model-v0-embeddings) (ODC-BY) and the
  [Clay v1.5 NAIP embeddings](https://source.coop/clay/clay-v1-5-naip-2) are outside the scope
  of [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).

## Join on the grid cell

`cell_id` is the Major TOM cell id in all of LGND's files. Within the 2560 m products it joins
the per-scene rows to the monthly rows of the same chip. Near Boulder, Colorado, in June 2024:

```sql
SET enable_progress_bar = false;
WITH scene AS (
    SELECT cell_id, stac_item_id, datetime
    FROM read_parquet([
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_0.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_1.parquet'
    ])
    WHERE bbox.xmin > -105.4 AND bbox.xmax < -105.1 AND bbox.ymin > 39.9 AND bbox.ymax < 40.1
),
monthly AS (
    SELECT cell_id, stac_item_id, datetime
    FROM read_parquet('https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/year=2024/month=06/data_01c1fab1-0004-5b1c-0009-b72e01d3104e_322_4_0.parquet')
    WHERE bbox.xmin > -105.4 AND bbox.xmax < -105.1 AND bbox.ymin > 39.9 AND bbox.ymax < 40.1
)
SELECT s.cell_id, s.stac_item_id AS scene, m.stac_item_id AS chosen_for_month,
       s.stac_item_id = m.stac_item_id AS same_scene
FROM scene s JOIN monthly m USING (cell_id)
ORDER BY s.cell_id, scene;
```

`cell_id` is a 32-character hex id, not Major TOM's `grid_cell` name such as `433U_1006R`, and
LGND does not document how it is built. A join to Major TOM's own tables therefore has to go
through geometry.

## Licence

All three collections are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode). Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## How this mirror stays current

A [weekly workflow](https://github.com/portolan-mirrors/clay-embeddings/blob/main/.github/workflows/sync.yml) lists LGND's three prefixes
anonymously. It rereads the footer and checksum of new or changed files only, and rebuilds a
year's index only when its files changed. Contact: [nissim@radiant.earth](mailto:nissim@radiant.earth).
