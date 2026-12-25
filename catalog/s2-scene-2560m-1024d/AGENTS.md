# AGENTS.md: s2-scene-2560m-1024d

Per scene, 2560 m, 1024 dims. Read the [catalog AGENTS.md](../AGENTS.md) first: it covers
the index columns, CRS, checksums and casts that all three collections share.

## This collection

- Years: 2024, 2025; 2024-06 to 2025-06. Index:
  `s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=*/items.parquet`.
- Files: `https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=<cell>/year=<YYYY>/month=<MM>/...`,
  2,383 of them, 129 MB on average.
- Vectors: `FLOAT[1024]`, 2560 m chips.

## Particular to it

- `clay/lgnd-clay-v1-5-sentinel-2-l2a` is unlisted on Source Cooperative. Its README says "the LGND team plans to fix these data gaps and push embeddings for more time steps", and estimates the product "about ~99.7% complete".
- `cell_id` is the same value for the same 2560 m cell in [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/README.md) and [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/README.md); the [root README](../README.md#join-on-the-grid-cell) joins them.
- A cell can have several rows in a month, one per scene that covers it: LGND embeds "the minimum number of scenes required to provide maximum spatial coverage while minimizing cloud cover" ([README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)).
- The partition is LGND's "first 3 digits" of the MGRS tile: the grid zone (`13T`) for UTM zones 10 to 60, but zone, band and 100 km column (`1GE`) for zones 1 to 9. The density tiles draw those as narrow column strips.
- LGND splits a partition into several files (`..._0.parquet`, `..._1.parquet`); the second style counts them.
- Vectors have 1024 values, read from every file's footer. Cast with `embedding::FLOAT[1024]`.

## Similarity search

The five chips near Boulder most like the one nearest the city centre, in
2025-06:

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

## Related

- [s2-monthly-1280m-256d](../s2-monthly-1280m-256d/AGENTS.md): monthly, 1280 m, 256 dims.
- [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/AGENTS.md): monthly, 2560 m, 1024 dims.

## Provenance

Listing of `clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/`, a HEAD per file (CRC64NVME) and every footer (rows, `bbox` and
`datetime` statistics, vector length), by `tools/upstream.py`. `sync.yml` lists the prefix
weekly, rereads only new or changed files and rebuilds only the years they belong to.
