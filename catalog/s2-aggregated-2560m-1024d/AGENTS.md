# AGENTS.md: s2-aggregated-2560m-1024d

Monthly, 2560 m, 1024 dims. Read the [catalog AGENTS.md](../AGENTS.md) first: it covers
the index columns, CRS, checksums and casts that all three collections share.

## This collection

- Years: 2024, 2025; 2024-06 to 2025-06. Index:
  `s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/index/year=*/items.parquet`.
- Files: `https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=<cell>/year=<YYYY>/month=<MM>/...`,
  1,021 of them, 192 MB on average.
- Vectors: `FLOAT[1024]`, 2560 m chips.

## Particular to it

See [What is particular to this collection](README.md#what-is-particular-to-this-collection) in
the README.

`chips_id` against the scene rows, by whether the scene matches:

```sql
SET enable_progress_bar = false;
WITH s AS (
    SELECT cell_id, chips_id, stac_item_id FROM read_parquet([
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_0.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_1.parquet'
    ])
    WHERE bbox.xmin > -106 AND bbox.xmax < -104 AND bbox.ymin > 39 AND bbox.ymax < 41
),
a AS (
    SELECT cell_id, chips_id, stac_item_id FROM read_parquet('https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/year=2024/month=06/data_01c1fab1-0004-5b1c-0009-b72e01d3104e_322_4_0.parquet')
    WHERE bbox.xmin > -106 AND bbox.xmax < -104 AND bbox.ymin > 39 AND bbox.ymax < 41
)
SELECT s.stac_item_id = a.stac_item_id AS same_scene, s.chips_id = a.chips_id AS same_chip,
       count(*) AS matches
FROM s JOIN a USING (cell_id)
GROUP BY ALL
ORDER BY ALL;
```
<!-- claim check: WITH s AS (SELECT cell_id, chips_id, stac_item_id FROM read_parquet([
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_0.parquet',
        'https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/data_01c1fab1-0004-5b20-0009-b72e01d10bc6_115_2_1.parquet'
    ]) WHERE bbox.xmin > -106 AND bbox.xmax < -104 AND bbox.ymin > 39 AND bbox.ymax < 41), a AS (SELECT cell_id, chips_id, stac_item_id FROM read_parquet('https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/year=2024/month=06/data_01c1fab1-0004-5b1c-0009-b72e01d3104e_322_4_0.parquet') WHERE bbox.xmin > -106 AND bbox.xmax < -104 AND bbox.ymin > 39 AND bbox.ymax < 41) SELECT s.cell_id FROM s JOIN a USING (cell_id) WHERE (s.stac_item_id = a.stac_item_id) IS DISTINCT FROM (s.chips_id = a.chips_id) -->

## Similarity search

The five chips near Boulder most like the one nearest the city centre, in
2025-06:

```sql
SET enable_progress_bar = false;
WITH chips AS (
    SELECT cell_id, (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat,
           embedding::FLOAT[1024] AS v
    FROM read_parquet('https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/year=2025/month=06/data_01c1fab1-0004-5b1c-0009-b72e01d3104e_322_0_0.parquet')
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
- [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/AGENTS.md): per scene, 2560 m, 1024 dims.

## Provenance

Listing of `clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/`, a HEAD per file (CRC64NVME) and every footer (rows, `bbox` and
`datetime` statistics, vector length), by `tools/upstream.py`. `sync.yml` lists the prefix
weekly, rereads only new or changed files and rebuilds only the years they belong to.
