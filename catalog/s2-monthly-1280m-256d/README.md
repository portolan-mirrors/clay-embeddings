# Clay v1.5 Sentinel-2 monthly embeddings, 1280 m chips, 256 dimensions

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/collection.json) · [Source repository](https://github.com/portolan-mirrors/clay-embeddings) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

An index of LGND's [Clay v1.5](https://madewithclay.org/) embeddings in
[clay/lgnd-embeddings](https://source.coop/clay/lgnd-embeddings): one embedding per 1280 m Major TOM cell per month, deduplicated from LGND's scene-level embeddings, for 112 months from January 2017 to April 2026, computed from Sentinel-2 L2A scenes that LGND's [scene table](https://data.source.coop/clay/lgnd-embeddings/rasters/README.md) lists with their COG URLs. In all,
9,327,031,906 vectors of 256 values in 52,565 GeoParquet files
(9.60 TB). The files stay in LGND's bucket. This catalog adds a stac-geoparquet index
per year and density tiles. The [catalog README](../README.md) explains the embeddings and the
columns of the files. Read [AGENTS.md](AGENTS.md) before you query.

![Embeddings per month](thumbnail.png)

| Year | Months | Files | Embeddings | Size | Index |
|---|---|---:|---:|---:|---|
| 2017 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,328 | 1,025,837,645 | 1.06 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2017/items.parquet) |
| 2018 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,847 | 1,103,003,084 | 1.14 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2018/items.parquet) |
| 2019 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,598 | 1,127,315,346 | 1.16 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2019/items.parquet) |
| 2020 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,168 | 828,242,084 | 851.7 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2020/items.parquet) |
| 2021 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 3,488 | 409,338,752 | 422.0 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2021/items.parquet) |
| 2022 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,530 | 1,157,994,921 | 1.19 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2022/items.parquet) |
| 2023 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,171 | 1,133,351,111 | 1.17 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2023/items.parquet) |
| 2024 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 5,771 | 1,052,795,019 | 1.08 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2024/items.parquet) |
| 2025 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12 | 6,345 | 1,089,970,528 | 1.12 TB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2025/items.parquet) |
| 2026 | 01, 02, 03, 04 | 2,319 | 399,183,416 | 409.3 GB | [items.parquet](https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2026/items.parquet) |

LGND's layout under `clay/lgnd-embeddings/`: `monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=<gh>/year=<YYYY>/month=<MM>/<hash>.parquet`. The spatial partition (`geohash`) is a
two-character geohash.

## What is particular to this collection

- Some months have far fewer files than the others (under 60 % of the median): 2021-04 (274 files), 2021-05 (242 files), 2021-06 (239 files), 2021-07 (240 files), 2021-08 (263 files), 2024-06 (229 files), 2025-06 (238 files). LGND does not say why.
- `cell_id` here is a 1280 m cell. The 2560 m collections use another grid, so do not join them to this one on `cell_id`.
- LGND's `lgnd-embeddings` also has a `chip_size=2560m/dims=1024` partition. On 2026-12-25 it held 972 files; the 12 this mirror sampled hold 256-value vectors and a null `chips_id`, not what the path says, so it is left out. The 1024-value 2560 m embeddings are in [s2-aggregated-2560m-1024d](../s2-aggregated-2560m-1024d/README.md).
- The `scene-level/` folder of `lgnd-embeddings` is "COMING SOON" in LGND's [README](https://data.source.coop/clay/lgnd-embeddings/README.md), so it is not indexed.
- Vectors have 256 values, read from every file's footer. Cast with `embedding::FLOAT[256]`.

## Find and read embeddings

Files near Boulder, Colorado, in 2026, from the index:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('https://data.source.coop/portolan-mirrors/clay-embeddings/s2-monthly-1280m-256d/index/year=2026/items.parquet')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

The chips of 2026-04 there. DuckDB skips row groups by their `bbox`
statistics:

```sql
SET enable_progress_bar = false;
SELECT cell_id, stac_item_id, datetime, len(embedding) AS dims
FROM read_parquet('https://data.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=9x/year=2026/month=04/383d4d03436e.parquet')
WHERE bbox.xmin > -105.3 AND bbox.xmax < -105.2 AND bbox.ymin > 40.0 AND bbox.ymax < 40.05
LIMIT 5;
```

[AGENTS.md](AGENTS.md) has a similarity search over these files.

## Styles

| Style | What it shows |
|---|---|
| Embeddings per month (default) | Each partition cell coloured by its embeddings per month (all its rows divided by the months it has files for), in five classes with breaks at 25,000, 80,000, 170,000, 300,000. Cells with more land hold more chips, so the map shows where the embeddings are. |
| Months covered | Each partition cell coloured by the number of months it has files for, with breaks at 56, 87, 99, 110 months. |

## Licence and attribution

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode), per LGND's [README](https://data.source.coop/clay/lgnd-embeddings/README.md): "All products are licensed under CC BY 4.0". Credit "Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. Contains modified Copernicus Sentinel data."

## Provenance

An anonymous listing of `s3://us-west-2.opendata.source.coop/clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/chip_size=1280m/dims=256/`
(52,565 files), a HEAD request per file for its CRC64NVME checksum and a read of every
footer, by [`tools/`](https://github.com/portolan-mirrors/clay-embeddings/tree/main/tools). Tracking issue: [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
