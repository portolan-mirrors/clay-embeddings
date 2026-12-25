# Clay v1.5 Sentinel-2 embeddings (LGND): Portolan mirror

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/clay-embeddings/catalog.json) · [Published catalog](https://data.source.coop/portolan-mirrors/clay-embeddings/catalog.json) · [Report a problem](https://github.com/portolan-mirrors/clay-embeddings/issues) · [Hosting repository](https://source.coop/portolan-mirrors/clay-embeddings)

A git-backed [Portolan](https://www.portolan-sdi.org/) catalog of the
[Clay v1.5](https://madewithclay.org/) Sentinel-2 L2A embeddings that
[LGND](https://lgnd.ai/) publishes, CC BY 4.0, in the
[Clay account](https://source.coop/clay) on Source Cooperative:

- `s2-monthly-1280m-256d`: one 256-value embedding per 1280 m Major TOM cell
  per month, January 2017 onwards (`lgnd-embeddings`);
- `s2-aggregated-2560m-1024d`: one 1024-value embedding per 2560 m cell per
  month, June 2024 and June 2025 when this mirror was built
  (`lgnd-clay-v1-5-sentinel-2-l2a/aggregated`);
- `s2-scene-2560m-1024d`: the same chips per selected scene
  (`lgnd-clay-v1-5-sentinel-2-l2a/scene`).

LGND's GeoParquet files stay where they are. This mirror adds a
stac-geoparquet index per year with every file's size, CRC64NVME checksum,
row count, box and time range, density tiles, styles, thumbnails and
documentation, including DuckDB recipes for a similarity search and the join
on `cell_id`. Major TOM is linked, not copied.

Tracking issue: [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).

## How this mirror stays current

[`sync.yml`](.github/workflows/sync.yml) runs weekly on a GitHub-hosted
runner, with no agent and no repository secret:

1. It downloads the state the published catalog was built from (`sync/` in
   the bucket).
2. It lists LGND's three prefixes anonymously (about 56,000 objects) and
   compares key, ETag and size with the state. Only new or changed files get
   a HEAD request (checksum) and a footer read.
3. It rebuilds only the years whose files changed, and the density tiles and
   thumbnail of their collection. A week with no change publishes nothing.
4. It gates the rebuilt tree with the same checks as CI, publishes it through
   the org's OIDC role (`arn:aws:iam::939788573396:role/source-coop-portolan-mirrors`),
   then advances the published state. A separate job commits the regenerated
   metadata to `main`.
5. Every run then compares the publication with `main` and runs the
   documented queries, and opens or closes a "Scheduled sync failed" issue.

[`publish.yml`](.github/workflows/publish.yml) republishes `main` after every
merge, and [`docs-check.yml`](.github/workflows/docs-check.yml) runs the
documented queries against the publication weekly.

## Layout

| Path | What it is |
|---|---|
| `catalog/` | The published tree. Tracked metadata; data files are git-ignored |
| `tools/` | Listing and footers, index, density tiles, thumbnails, generator, sync, publish |
| `tests/` | The gates: links, STAC schemas, rashid, generated tree, sync logic, documented queries |
| `catalog.publish.yaml` | Where it publishes |
| `AGENTS.md` | How to build, publish and maintain it |

Licence of this repository's code: Apache 2.0 ([LICENSE](LICENSE)). The data
are LGND's, under CC BY 4.0.
