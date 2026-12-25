# AGENTS.md: Clay v1.5 embeddings mirror

Every claim here is from LGND's READMEs or measured from the files.

## What this catalog holds

Three collections of LGND's Clay v1.5 Sentinel-2 L2A embeddings, each indexed by year:

- [s2-monthly-1280m-256d](s2-monthly-1280m-256d/AGENTS.md): monthly, 1280 m, 256 dims, 2017-01 to 2026-04.
- [s2-aggregated-2560m-1024d](s2-aggregated-2560m-1024d/AGENTS.md): monthly, 2560 m, 1024 dims, 2024-06 to 2025-06.
- [s2-scene-2560m-1024d](s2-scene-2560m-1024d/AGENTS.md): per scene, 2560 m, 1024 dims, 2024-06 to 2025-06.

Root: `https://data.source.coop/portolan-mirrors/clay-embeddings/catalog.json`.

## How to read it

The indexes are stac-geoparquet. Read one year over HTTPS, or every year of every collection
with an `s3://` glob:

```sql
SET enable_progress_bar = false;
SET s3_region = 'us-west-2';
SELECT collection, year, count(*) AS files, sum("table:row_count") AS embeddings
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/*/index/year=*/items.parquet', hive_partitioning = true, union_by_name = true)
GROUP BY ALL
ORDER BY ALL;
```

Each row's `assets.embeddings.href` is LGND's GeoParquet file on `data.source.coop`. The files
are public, answer cross-origin Range requests, and need no credentials.

## Join keys

`cell_id` joins rows of the same chip size across LGND's products (scene and monthly at
2560 m). `stac_item_id` joins LGND's scene table. See [README.md](README.md#join-on-the-grid-cell)
for a tested query.

## Quirks

- Never compare vectors of different chip sizes or dimensions.
- `embedding` is `FLOAT[]`; cast to the fixed size before the array functions.
- `datetime` in the index is null; use `start_datetime` and `end_datetime`.
