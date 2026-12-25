# AGENTS.md: Clay v1.5 embeddings mirror

Every claim here is from LGND's READMEs or measured from the files. This file holds what the
three collections share; each collection's AGENTS.md holds only what is particular to it.

## What this catalog holds

- [s2-monthly-1280m-256d](s2-monthly-1280m-256d/AGENTS.md): monthly, 1280 m, 256 dims, 2017-01 to 2026-04.
- [s2-aggregated-2560m-1024d](s2-aggregated-2560m-1024d/AGENTS.md): monthly, 2560 m, 1024 dims, 2024-06 to 2025-06.
- [s2-scene-2560m-1024d](s2-scene-2560m-1024d/AGENTS.md): per scene, 2560 m, 1024 dims, 2024-06 to 2025-06.

Root: `https://data.source.coop/portolan-mirrors/clay-embeddings/catalog.json`.

## Layout

- Each collection has one item per year, `<YYYY>/<YYYY>.json`, whose `index` asset is
  `index/year=<YYYY>/items.parquet`: stac-geoparquet, one row per LGND file, with the columns in
  the collection's `table:columns`.
- `assets.embeddings.href` is LGND's GeoParquet file on `data.source.coop`, linked in place.
  The files are public, answer cross-origin Range requests, and need no credentials.
- The index's partition column (`geohash`, `geohash_l2` or `gzd`), `year` and `month` are the
  values of the file's path.

Every year of every collection at once:

```sql
SET enable_progress_bar = false;
SET s3_region = 'us-west-2';
SELECT collection, year, count(*) AS files, sum("table:row_count") AS embeddings
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/*/index/year=*/items.parquet', hive_partitioning = true, union_by_name = true)
GROUP BY ALL
ORDER BY ALL;
```

## Join keys

- `cell_id` joins rows of the same chip size across LGND's products (scene and monthly at
  2560 m); [README.md](README.md#join-on-the-grid-cell) has a tested query.
- `stac_item_id` is the Earth Search Sentinel-2 L2A item id. It joins the `id` of
  [LGND's scene table](https://data.source.coop/clay/lgnd-embeddings/rasters/collection=sentinel-2-l2a/stac.parquet) ([README](https://data.source.coop/clay/lgnd-embeddings/rasters/README.md)) for the scene's footprint and
  COG URLs.

## CRS

WGS 84 longitude and latitude (OGC:CRS84 in the files' `geo` metadata). `bbox` is in degrees.

## Quirks

- Never compare vectors of different chip sizes or dimensions: LGND publishes each as its own
  configuration.
- `embedding` is `FLOAT[]`; cast to the fixed length before `array_cosine_similarity`.
- Files are 100 MB or more on average. Filter on `bbox` and select only the columns you need.
- `datetime` in the index is null; `start_datetime` and `end_datetime` bound a file's
  acquisitions.
- `file:checksum` is a CRC64NVME multihash (`e50208` + 8 bytes), the full-object checksum S3
  stores. `aws s3api head-object --checksum-mode ENABLED` shows the same value in base64. The
  files are linked in place: if LGND replaces one, its checksum here is stale until the next
  weekly sync.

`tests/test_doc_queries.py` runs every query in these documents against the publication.
