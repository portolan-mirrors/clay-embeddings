# Clay v1.5 Sentinel-2 scene embeddings, 2560 m chips, 1024 dimensions

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/collection.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

An index of LGND's [Clay v1.5](https://madewithclay.org/) embeddings of Sentinel-2 L2A imagery in
[clay/lgnd-clay-v1-5-sentinel-2-l2a](https://source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a): one embedding per 2560 m Major TOM cell per selected Sentinel-2 scene (the `scene` product), for June 2024 and June 2025. Each embedding is a vector of
1024 float32 values for one 2560 m chip of the
[Major TOM](https://arxiv.org/abs/2402.12095) grid. In all, 77,910,487 embeddings in
2,383 GeoParquet files (306.8 GB), 2024-06 to 2025-06. The files stay in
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
| 2024 | 06 | 1,190 | 38,866,241 | 153.1 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2024/items.parquet) |
| 2025 | 06 | 1,193 | 39,044,246 | 153.8 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2025/items.parquet) |

LGND's layout under `clay/lgnd-clay-v1-5-sentinel-2-l2a/`: `scene/gzd=<GZD>/year=<YYYY>/month=<MM>/data_<...>.parquet`. The spatial partition is a
MGRS grid zone designator, such as `13T`. LGND takes "the first 3 digits" of the MGRS tile, so for UTM zones 1 to 9 it also holds the 100 km column letter, such as `1GE`.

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
| `embedding` | list<float32> | 1024 float32 values, the Clay v1.5 embedding |
| `bbox` | struct<xmin, ymin, xmax, ymax> | Box of the chip, the GeoParquet covering. |
| `geometry` | WKB polygon, OGC:CRS84 | Footprint of the chip. |

DuckDB reads `embedding` as `FLOAT[]`. Cast it to `FLOAT[1024]` for the array
functions. The vectors are raw model outputs: use cosine similarity, or normalise first.

## Find and read embeddings

The index says which files cover a place. Files near Boulder, Colorado, in 2025:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2025/items.parquet')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

Then read only the chips you need from the newest month's files. DuckDB uses the `bbox` statistics to skip
row groups:

```sql
SET enable_progress_bar = false;
SELECT cell_id, stac_item_id, datetime, len(embedding) AS dims
FROM read_parquet([
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_0.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_1.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_2.parquet'
    ])
WHERE bbox.xmin > -105.3 AND bbox.xmax < -105.2 AND bbox.ymin > 40.0 AND bbox.ymax < 40.05
LIMIT 5;
```

[AGENTS.md](AGENTS.md) has a similarity search and the join on `cell_id`.

## Styles

| Style | What it shows |
|---|---|
| Embeddings per month (default) | Each partition cell coloured by its embeddings per month (all its rows divided by the months it has files for), in five classes with breaks at 10,000, 32,000, 68,000, 100,000. Cells with more land hold more chips, so the map shows where the embeddings are. |
| Months covered | Each partition cell coloured by the number of months it has files for, with breaks at 2 months. |

## Licence and attribution

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode), per LGND's README: "This product is licensed under CC BY 4.0".
Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## Known limitations

- `cell_id` is a 32-character hex id, not the Major TOM grid name, and LGND does not say how it
  is built. It joins rows of the same chip size within LGND's products, but not to Major TOM's
  own `grid_cell` column. Join to Major TOM by geometry instead.
- Upstream files are linked in place: if LGND replaces one, its `file:checksum` here is stale
  until the next weekly sync.
- LGND: "For each MGRS tile, we embed the minimum number of scenes required to provide maximum spatial coverage while minimizing cloud cover" ([README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)). A cell can have more than one row in a month, one per scene that covers it.
- `clay/lgnd-clay-v1-5-sentinel-2-l2a` is unlisted on Source Cooperative. LGND's README there says "the LGND team plans to fix these data gaps and push embeddings for more time steps"; its newer public product is [lgnd-embeddings](https://source.coop/clay/lgnd-embeddings), indexed in [s2-monthly-1280m-256d](../s2-monthly-1280m-256d/README.md).

## Provenance

Built by [`tools/`](https://github.com/portolan-mirrors/clay-embeddings/tree/main/tools) from an anonymous listing of
`s3://us-west-2.opendata.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/`, a HEAD request per file for its
CRC64NVME checksum, and a read of every file's Parquet footer (row count, `bbox` and
`datetime` statistics). A [weekly sync](https://github.com/portolan-mirrors/clay-embeddings/blob/main/.github/workflows/sync.yml) repeats
the listing and rereads only files whose ETag or size changed. Tracking issue:
[portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
