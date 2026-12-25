# Clay v1.5 Sentinel-2 scene embeddings, 2560 m chips, 1024 dimensions

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/collection.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

An index of LGND's [Clay v1.5](https://madewithclay.org/) embeddings in
[clay/lgnd-clay-v1-5-sentinel-2-l2a](https://source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a): one embedding per 2560 m Major TOM cell per selected Sentinel-2 scene (the `scene` product), for June 2024 and June 2025, computed from Sentinel-2 L2A scenes of the AWS `sentinel-cogs` bucket ([LGND's README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)). In all,
77,910,487 vectors of 1024 values in 2,383 GeoParquet files
(306.8 GB). The files stay in LGND's bucket. This catalog adds a stac-geoparquet index
per year and density tiles. The [catalog README](../README.md) explains the embeddings and the
columns of the files. Read [AGENTS.md](AGENTS.md) before you query.

![Embeddings per month](thumbnail.png)

| Year | Months | Files | Embeddings | Size | Index |
|---|---|---:|---:|---:|---|
| 2024 | 06 | 1,190 | 38,866,241 | 153.1 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2024/items.parquet) |
| 2025 | 06 | 1,193 | 39,044,246 | 153.8 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2025/items.parquet) |

LGND's layout under `clay/lgnd-clay-v1-5-sentinel-2-l2a/`: `scene/gzd=<GZD>/year=<YYYY>/month=<MM>/data_<...>.parquet`. The spatial partition (`gzd`) is a
MGRS grid zone designator, such as `13T`. LGND takes "the first 3 digits" of the MGRS tile, so for UTM zones 1 to 9 it also holds the 100 km column letter, such as `1GE`.

## What is particular to this collection

- `clay/lgnd-clay-v1-5-sentinel-2-l2a` is unlisted on Source Cooperative. Its README says "the LGND team plans to fix these data gaps and push embeddings for more time steps", and estimates the product "about ~99.7% complete".
- `cell_id` is the same value for the same 2560 m cell in [s2-scene-2560m-1024d](../s2-scene-2560m-1024d/README.md) and [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/README.md); the [root README](../README.md#join-on-the-grid-cell) joins them.
- A cell can have several rows in a month, one per scene that covers it: LGND embeds "the minimum number of scenes required to provide maximum spatial coverage while minimizing cloud cover" ([README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md)).
- The partition is LGND's "first 3 digits" of the MGRS tile: the grid zone (`13T`) for UTM zones 10 to 60, but zone, band and 100 km column (`1GE`) for zones 1 to 9. The density tiles draw those as narrow column strips.
- LGND splits a partition into several files (`..._0.parquet`, `..._1.parquet`); the second style counts them.
- Vectors have 1024 values, read from every file's footer. Cast with `embedding::FLOAT[1024]`.

## Find and read embeddings

Files near Boulder, Colorado, in 2025, from the index:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-scene-2560m-1024d/index/year=2025/items.parquet')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

The chips of 2025-06 there. DuckDB skips row groups by their `bbox`
statistics:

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

[AGENTS.md](AGENTS.md) has a similarity search over these files.

## Styles

| Style | What it shows |
|---|---|
| Embeddings per month (default) | Each partition cell coloured by its embeddings per month (all its rows divided by the months it has files for), in five classes with breaks at 10,000, 32,000, 68,000, 100,000. Cells with more land hold more chips, so the map shows where the embeddings are. |
| Files per cell | Each partition cell coloured by the number of files LGND split it into, over all months, with breaks at 2, 4, 6 files. |

## Licence and attribution

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode), per LGND's [README](https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md): "This product is licensed under CC BY 4.0". Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## Provenance

An anonymous listing of `s3://us-west-2.opendata.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/`
(2,383 files), a HEAD request per file for its CRC64NVME checksum and a read of every
footer, by [`tools/`](https://github.com/portolan-mirrors/clay-embeddings/tree/main/tools). Tracking issue: [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
