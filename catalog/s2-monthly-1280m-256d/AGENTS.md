# AGENTS.md: s2-monthly-1280m-256d

Monthly, 1280 m, 256 dims. Read the [catalog AGENTS.md](../AGENTS.md) first: it covers
the index columns, CRS, checksums and casts that all three collections share.

## This collection

- Years: 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026; 2017-01 to 2026-04. Index:
  `s3://us-west-2.opendata.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=*/items.parquet`.
- Files: `https://data.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=<cell>/year=<YYYY>/month=<MM>/...`,
  52,565 of them, 183 MB on average.
- Vectors: `FLOAT[256]`, 1280 m chips.

## Particular to it

- Some months have far fewer files than the others (under 60 % of the median): 2021-04 (274 files), 2021-05 (242 files), 2021-06 (239 files), 2021-07 (240 files), 2021-08 (263 files), 2024-06 (229 files), 2025-06 (238 files). LGND does not say why.
- `cell_id` here is a 1280 m cell. The 2560 m collections use another grid, so do not join them to this one on `cell_id`.
- LGND's `lgnd-embeddings` also has a `chip_size=2560m/dims=1024` partition. On 2026-12-25 it held 972 files; the 12 this mirror sampled hold 256-value vectors and a null `chips_id`, not what the path says, so it is left out. The 1024-value 2560 m embeddings are in [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/README.md).
- The `scene-level/` folder of `lgnd-embeddings` is "COMING SOON" in LGND's [README](https://data.source.coop/clay/lgnd-embeddings/README.md), so it is not indexed.
- Vectors have 256 values, read from every file's footer. Cast with `embedding::FLOAT[256]`.

## Similarity search

The five chips near Boulder most like the one nearest the city centre, in
2026-04:

```sql
SET enable_progress_bar = false;
WITH chips AS (
    SELECT cell_id, (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat,
           embedding::FLOAT[256] AS v
    FROM read_parquet('https://data.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=9x/year=2026/month=04/383d4d03436e.parquet')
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

- [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/AGENTS.md): monthly, 2560 m, 1024 dims.
- [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/AGENTS.md): per scene, 2560 m, 1024 dims.

## Provenance

Listing of `clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/`, a HEAD per file (CRC64NVME) and every footer (rows, `bbox` and
`datetime` statistics, vector length), by `tools/upstream.py`. `sync.yml` lists the prefix
weekly, rereads only new or changed files and rebuilds only the years they belong to.
