# Clay v1.5 embeddings mirror: git-backed Portolan catalog

The tools and the tracked metadata of a Portolan catalog of LGND's Clay v1.5
Sentinel-2 L2A embeddings, which sit in the Clay organisation's Source
Cooperative account (`clay/lgnd-embeddings` and the unlisted
`clay/lgnd-clay-v1-5-sentinel-2-l2a`). It is published to Source Cooperative
at `s3://portolan-mirrors/clay-embeddings` and served at
<https://data.source.coop/portolan-mirrors/clay-embeddings/catalog.json>.
Tracking issue: [portolan-data#173](https://github.com/portolan-sdi/portolan-data/issues/173).
Contact: nissim@radiant.earth.

LGND's files (about 10 TB of GeoParquet) are never copied. The index rows
link them in place on data.source.coop, which answers cross-origin Range
requests. The per-year partitions, the density tiles and the metadata are the
only bytes this repository publishes.

Use conventional commits.

### Scope

Three collections, defined in `tools/upstream.py` (`SOURCES`):

- `s2-monthly-1280m-256d`: `lgnd-embeddings/monthly-aggregated/.../chip_size=1280m/dims=256/`;
- `s2-aggregated-2560m-1024d`: `lgnd-clay-v1-5-sentinel-2-l2a/aggregated/`;
- `s2-scene-2560m-1024d`: `lgnd-clay-v1-5-sentinel-2-l2a/scene/`.

Left out on purpose: `lgnd-embeddings`' `chip_size=2560m/dims=1024` partition
(its vectors have 256 values and `chips_id` is null), its unreleased
`scene-level/`, and Major TOM (CC BY-SA 4.0, tens of TB; linked only).

### Edit the generator, not its output

`tools/build_catalog.py` writes every STAC object, `README.md`, `AGENTS.md`
and style under `catalog/`; `tools/make_thumbnail.py` renders the
thumbnails; `tools/icon.py` draws the root icon. Nothing under `catalog/` is
hand-written. The partitions (`index/year=*/items.parquet`) and the density
tiles (`cells.pmtiles`) are git-ignored: they are built and published, never
committed.

### State

- `work/state/files/<collection>.parquet`: one row per upstream file (key,
  ETag, size, LastModified, CRC64NVME checksum, footer row count, `bbox` and
  `datetime` statistics).
- `work/state/<collection>.json`: per year, the fingerprint of its files, the
  counts, the box and the partition's size and sha256; per collection, the
  density tiles.

Both are published at `sync/` in the bucket, and
`tools/build_catalog.py --from-published` rebuilds the tracked tree from
them. `pending_footprints` or `pending_thumbnail` names what a sync still has
to rebuild: rerunning `tools/sync.py` finishes it. Never hand-edit a state
file.

### Building from scratch

```bash
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -r requirements.txt 'rashid>=0.5.2,<0.6.0'
.venv/bin/python tools/sync.py          # list, footers, indexes, tiles, thumbnails, tree
.venv/bin/python tests/run_all.py
```

A first run reads about 56,000 Parquet footers and as many HEAD requests
(about 8 minutes at 16 workers in us-west-2). It needs tippecanoe and the
GDAL command line tools.

### Publishing

CI publishes: `.github/workflows/sync.yml` (weekly, after a change upstream)
and `.github/workflows/publish.yml` (on every push to main, while that commit
is still the tip), both with the org's OIDC role
(`arn:aws:iam::939788573396:role/source-coop-portolan-mirrors`). No
repository secret is involved. To publish by hand, through data.source.coop
with the `source-coop-proxy` AWS profile (`credential_process = source-coop
creds`); do not export `source-coop creds` into the shell:

```bash
.venv/bin/python tools/publish.py --via-proxy --confirm \
  && .venv/bin/python tools/publish_state.py --via-proxy --confirm
```

`tools/publish.py` runs `tools/preflight.py` first, uploads only changed
files and never deletes. `tools/publish_state.py` refuses a state with a
pending rebuild. This repository does not use `portolan push`.

### Validation

`python3 tests/run_all.py` after a build. `tests/test_doc_queries.py` runs the
documented queries (published URLs, or `DOCS_BASE=catalog` before a
publish). Do not run `portolan check` or rashid with data checks on the
upstream files: they would read 10 TB.

### The conformance allow-list

`ACCEPTED` in `tests/test_conformance.py` is empty. Never add an entry
without a matching row in `docs/conformance.md`.
