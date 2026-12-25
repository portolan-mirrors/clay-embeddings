# AGENTS.md: s2-scene-2560m-1024d

Every claim here is from LGND's READMEs or measured from the files.

## Layout

- One item per year, `<YYYY>/<YYYY>.json`, whose `index` asset is
  `index/year=<YYYY>/items.parquet`: stac-geoparquet, one row per LGND file.
- Years: 2024, 2025. Glob all of them with
  `s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=*/items.parquet` and `hive_partitioning = true`.
- LGND's files stay in their bucket, at `assets.embeddings.href`
  (`https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/...`). The `gzd`, `year` and `month` columns of
  the index are the partition values of that path.

## Join keys

- Index to files: `assets.embeddings.href`, one file per row.
- `cell_id` (in the files) identifies a 2560 m Major TOM cell. It is the same value for the same cell in the 2560 m scene and aggregated collections. It is
  opaque: not the Major TOM grid name.
- `stac_item_id` is the Earth Search Sentinel-2 L2A item id. It joins
  [LGND's scene table](https://data.source.coop/clay/lgnd-embeddings/rasters/collection=sentinel-2-l2a/stac.parquet) (`id` column; [README](https://data.source.coop/clay/lgnd-embeddings/rasters/README.md)) for the scene's
  footprint and COG URLs.
- LGND publishes each chip size and dimension as its own configuration. Do not compare
  vectors across them.

## CRS

WGS 84 longitude and latitude (OGC:CRS84 in the files' `geo` metadata). `bbox` is in degrees.

## Quirks

- `embedding` is `FLOAT[]` in DuckDB. Cast to `FLOAT[1024]` before
  `array_cosine_similarity`.
- A file averages 129 MB. Filter on `bbox` and select only the columns you need.
- `datetime` in the index is null; `start_datetime` and `end_datetime` bound the file's
  acquisitions.
- `file:checksum` is a CRC64NVME multihash (`e50208` + 8 bytes), the full-object checksum S3
  stores. `aws s3api head-object --checksum-mode ENABLED` shows the same value in base64.

## Recipes

Files and embeddings per year:

```sql
SET enable_progress_bar = false;
SELECT year, count(*) AS files, sum("table:row_count") AS embeddings
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2025/items.parquet')
GROUP BY year;
```

Similarity search: the five chips near Boulder most like the one nearest the city centre,
in 2025-06, the newest month with files that cover it:

```sql
SET enable_progress_bar = false;
WITH chips AS (
    SELECT cell_id, (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat,
           embedding::FLOAT[1024] AS v
    FROM read_parquet([
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_0.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_1.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2025/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_0_2.parquet'
    ])
    WHERE bbox.xmin > -105.6 AND bbox.xmax < -104.9 AND bbox.ymin > 39.8 AND bbox.ymax < 40.3
),
q AS (SELECT cell_id, v FROM chips ORDER BY abs(lon + 105.27) + abs(lat - 40.015) LIMIT 1)
SELECT chips.cell_id, round(chips.lon, 3) AS lon, round(chips.lat, 3) AS lat,
       round(array_cosine_similarity(chips.v, q.v), 4) AS similarity
FROM chips, q
WHERE chips.cell_id <> q.cell_id
ORDER BY similarity DESC
LIMIT 5;
```

`tests/test_doc_queries.py` runs every query in these documents against the publication.
