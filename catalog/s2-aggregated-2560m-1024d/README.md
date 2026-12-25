# Clay v1.5 Sentinel-2 monthly embeddings, 2560 m chips, 1024 dimensions

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/collection.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

An index of LGND's [Clay v1.5](https://madewithclay.org/) embeddings in
[clay/lgnd-clay-v1-5-sentinel-2-l2a](https://source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a): one embedding per 2560 m Major TOM cell per month (the `aggregated` product), for June 2024 and June 2025, computed from Sentinel-2 L2A scenes of the AWS `sentinel-cogs` bucket ([LGND's README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)). In all,
49,785,116 vectors of 1024 values in 1,021 GeoParquet files
(196.4 GB). The files stay in LGND's bucket. This catalog adds a stac-geoparquet index
per year and density tiles. The [catalog README](../README.md) explains the embeddings and the
columns of the files. Read [AGENTS.md](AGENTS.md) before you query.

![Embeddings per month](thumbnail.png)

| Year | Months | Files | Embeddings | Size | Index |
|---|---|---:|---:|---:|---|
| 2024 | 06 | 510 | 24,880,738 | 98.1 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/index/year=2024/items.parquet) |
| 2025 | 06 | 511 | 24,904,378 | 98.2 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/index/year=2025/items.parquet) |

LGND's layout under `clay/lgnd-clay-v1-5-sentinel-2-l2a/`: `aggregated/geohash_l2=<gh>/year=<YYYY>/month=<MM>/data_<...>.parquet`. The spatial partition (`geohash_l2`) is a
two-character geohash.

## What is particular to this collection

- `clay/lgnd-clay-v1-5-sentinel-2-l2a` is unlisted on Source Cooperative. Its README says "the LGND team plans to fix these data gaps and push embeddings for more time steps", and estimates the product "about ~99.7% complete".
- `cell_id` is the same value for the same 2560 m cell in [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/README.md) and [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/README.md); the [root README](../README.md#join-on-the-grid-cell) joins them.
- One row per cell per month: LGND selects "one representative embedding per month for each MajorTOM cell" ([README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)). `stac_item_id` names the scene it chose, and `chips_id` is that scene row's `chips_id` in [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/README.md). In the June 2024 files of both collections that cover Boulder, read within 106 W to 104 W and 39 N to 41 N, every cell match with the same scene had the same `chips_id`, and no match with another scene did; AGENTS.md has the query and names the files.
- Vectors have 1024 values, read from every file's footer. Cast with `embedding::FLOAT[1024]`.

## Find and read embeddings

Files near Boulder, Colorado, in 2025, from the index:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-aggregated-2560m-1024d/index/year=2025/items.parquet')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

The chips of 2025-06 there. DuckDB skips row groups by their `bbox`
statistics:

```sql
SET enable_progress_bar = false;
SELECT cell_id, stac_item_id, datetime, len(embedding) AS dims
FROM read_parquet('https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/year=2025/month=06/data_01c1fab1-0004-5b1c-0009-b72e01d3104e_322_0_0.parquet')
WHERE bbox.xmin > -105.3 AND bbox.xmax < -105.2 AND bbox.ymin > 40.0 AND bbox.ymax < 40.05
LIMIT 5;
```

[AGENTS.md](AGENTS.md) has a similarity search over these files.

## Styles

| Style | What it shows |
|---|---|
| Embeddings per month (default) | Each partition cell coloured by its embeddings per month (all its rows divided by the months it has files for), in five classes with breaks at 8,300, 30,000, 60,000, 88,000. Cells with more land hold more chips, so the map shows where the embeddings are. |
| Size per cell | Each partition cell coloured by the total size of its files, with breaks at 0.1, 0.2, 0.5, 0.7 GB. |

## Licence and attribution

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode), per LGND's [README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md): "This product is licensed under CC BY 4.0". Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## Provenance

An anonymous listing of `s3://us-west-2.opendata.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/`
(1,021 files), a HEAD request per file for its CRC64NVME checksum and a read of every
footer, by [`tools/`](https://github.com/portolan-mirrors/clay-embeddings/tree/main/tools). Tracking issue: [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
