"""Build the per-year stac-geoparquet partitions and the sync state.

One row per upstream GeoParquet file, in
``catalog/<collection>/index/year=<YYYY>/items.parquet``. Each row is a STAC
item whose one asset, ``embeddings``, links the file in place on
data.source.coop with its size and full-object CRC64NVME checksum. The row's
geometry is the box of the file's chips (row-group statistics of its ``bbox``
covering column), and its start and end times are the first and last
acquisition in the file.

``work/state/<collection>.json`` records, per year, a fingerprint of its files
(key, ETag, size), the counts, the box and the partition's size and sha256. A
year whose fingerprint did not move keeps its partition.

    python tools/build_index.py [--collections ...] [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upstream  # noqa: E402

ROOT = upstream.ROOT
CATALOG = ROOT / "catalog"
STATE = ROOT / "work" / "state"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PARQUET = "application/vnd.apache.parquet"
PUBLIC = "https://data.source.coop/portolan-mirrors/clay-embeddings"


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(cid: str) -> dict:
    p = STATE / f"{cid}.json"
    return json.loads(p.read_text()) if p.exists() else {"collection": cid, "periods": {}}


def partition_path(cid: str, year: str) -> Path:
    return CATALOG / cid / "index" / f"year={year}" / "items.parquet"


def fingerprint(files: list[dict]) -> str:
    h = hashlib.sha256()
    for f in sorted(files, key=lambda r: r["key"]):
        h.update(f"{f['key']}\t{f['etag']}\t{f['size']}\n".encode())
    return h.hexdigest()


def item_id(cid: str, f: dict) -> str:
    """Unique per file: ``<cell>_<YYYY>-<MM>_<file stem>``."""
    stem = f["key"].rsplit("/", 1)[1].removesuffix(".parquet")
    return f"{f['cell']}_{f['year']}-{f['month']:02d}_{stem}"


def row_for(cid: str, f: dict) -> dict:
    src = upstream.SOURCES[cid]
    if not f.get("checksum"):
        raise SystemExit(f"{f['key']}: no checksum; rerun tools/upstream.py")
    box = [f["xmin"], f["ymin"], f["xmax"], f["ymax"]]
    ring = [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]],
            [box[0], box[1]]]
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [FILE_EXT, TABLE_EXT],
        "id": item_id(cid, f),
        "collection": cid,
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "bbox": box,
        "properties": {
            "datetime": None,
            "start_datetime": f["dt_min"],
            "end_datetime": f["dt_max"],
            src["cell"]: f["cell"],
            "year": f["year"],
            "month": f["month"],
            "table:row_count": f["rows"],
            "clay:chip_size_m": src["chip_m"],
            "clay:dimensions": src["dims"],
            "clay:source_modified": f["last_modified"],
        },
        "links": [{"rel": "collection", "href": f"{PUBLIC}/{cid}/collection.json",
                   "type": "application/json"}],
        "assets": {
            "embeddings": {
                "href": upstream.href(f["key"]),
                "type": PARQUET,
                "roles": ["data"],
                "title": "Clay v1.5 embeddings (GeoParquet, LGND's file)",
                "file:size": f["size"],
                "file:checksum": f["checksum"],
            }
        },
    }


def write_partition(path: Path, rows: list[dict]) -> None:
    import rustac
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp.parquet")
    rustac.write_sync(str(tmp), rows)
    tmp.replace(path)


def bbox_of(files: list[dict]) -> list[float]:
    return [min(f["xmin"] for f in files), min(f["ymin"] for f in files),
            max(f["xmax"] for f in files), max(f["ymax"] for f in files)]


def build(cid: str, force: bool = False) -> list[str]:
    """Rebuild the partitions whose files changed. Returns the years rebuilt."""
    files = upstream.load(cid)
    if not files:
        raise SystemExit(f"{cid}: no file facts; run tools/upstream.py first")
    state = load_state(cid)
    by_year: dict[str, list[dict]] = {}
    for f in files:
        by_year.setdefault(str(f["year"]), []).append(f)
    rebuilt = []
    periods = {}
    for year, group in sorted(by_year.items()):
        fp = fingerprint(group)
        old = state["periods"].get(year)
        path = partition_path(cid, year)
        # An unchanged year keeps its partition, which may only be published (a CI
        # runner holds what it rebuilt); tools/preflight.py checks it is there.
        if not force and old and old["fingerprint"] == fp and (
                not path.exists() or sha256_file(path) == old["index"]["sha256"]):
            periods[year] = old
            continue
        rows = [row_for(cid, f) for f in sorted(group, key=lambda r: r["key"])]
        if len({r["id"] for r in rows}) != len(rows):
            raise SystemExit(f"{cid} {year}: item ids are not unique")
        write_partition(path, rows)
        months = sorted({f["month"] for f in group})
        periods[year] = {
            "fingerprint": fp,
            "files": len(group),
            "rows": sum(f["rows"] for f in group),
            "bytes": sum(f["size"] for f in group),
            "cells": len({f["cell"] for f in group}),
            "months": months,
            "bbox": bbox_of(group),
            "start": min(f["dt_min"] for f in group),
            "end": max(f["dt_max"] for f in group),
            "source_modified": max(f["last_modified"] for f in group),
            "index": {"size": path.stat().st_size, "sha256": sha256_file(path)},
            "updated": now(),
            "pending": [],
        }
        rebuilt.append(year)
    for year in set(state["periods"]) - set(periods):
        stale = partition_path(cid, year)
        if stale.exists():
            stale.unlink()
        rebuilt.append(year)
    state["periods"] = periods
    if rebuilt:
        state["pending_footprints"] = True
        state["pending_thumbnail"] = True
        state["updated"] = now()
    write_json(STATE / f"{cid}.json", state)
    return rebuilt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--collections", nargs="*", default=list(upstream.COLLECTIONS))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    for cid in args.collections:
        print(cid, "rebuilt:", build(cid, args.force) or "nothing", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
