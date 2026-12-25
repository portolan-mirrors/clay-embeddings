"""The upstream files this catalog links, and the facts it records about them.

LGND publishes Clay v1.5 Sentinel-2 L2A embeddings in the Clay organisation's
Source Cooperative account, in two products:

* ``clay/lgnd-embeddings`` (public, June 2026): ``monthly-aggregated/``, one
  embedding per Major TOM cell per month, in two configurations (1280 m chips
  with 256 dimensions, 2017-01 onwards; and a ``chip_size=2560m/dims=1024``
  partition, June 2024 and June 2025, whose files hold 256-value vectors and
  no ``chips_id``, so this catalog leaves it out);
* ``clay/lgnd-clay-v1-5-sentinel-2-l2a`` (unlisted, January 2026, the product
  portolan-data#173 names): 2560 m chips with 1024 dimensions, June 2024 and
  June 2025, as ``scene/`` (one embedding per cell per selected scene) and
  ``aggregated/`` (one per cell per month).

Every file is GeoParquet in the bucket ``us-west-2.opendata.source.coop``,
served over HTTPS (with CORS) at ``https://data.source.coop/clay/...``.

For each file the listing gives key, ETag, size and LastModified. A HEAD
request with checksum mode returns the full-object CRC64NVME (every file was
uploaded in parts, so no ETag is an MD5), and a ranged GET of the Parquet
footer gives the row count, the bounding box (row-group statistics of the
``bbox`` covering column) and the time range. Only new or changed files
(key, ETag or size) are asked again.

    python tools/upstream.py [--collections ...] [--workers 16]

writes ``work/state/files/<collection>.parquet``.
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures as cf
import os
import re
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "work" / "state" / "files"
BUCKET = "us-west-2.opendata.source.coop"
HTTPS = "https://data.source.coop"

SOURCES = {
    "s2-monthly-1280m-256d": {
        "product": "clay/lgnd-embeddings",
        "prefix": "clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/"
                  "collection=sentinel-2-l2a/chip_size=1280m/dims=256/",
        "cell": "geohash", "chip_m": 1280, "dims": 256, "kind": "monthly",
    },
    "s2-aggregated-2560m-1024d": {
        "product": "clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "prefix": "clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/",
        "cell": "geohash_l2", "chip_m": 2560, "dims": 1024, "kind": "monthly",
    },
    "s2-scene-2560m-1024d": {
        "product": "clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "prefix": "clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/",
        "cell": "gzd", "chip_m": 2560, "dims": 1024, "kind": "scene",
    },
}
COLLECTIONS = tuple(SOURCES)

KEY_RE = re.compile(r"(?P<cellkey>geohash_l2|geohash|gzd)=(?P<cell>[^/]+)/year=(?P<year>\d{4})/"
                    r"month=(?P<month>\d{2})/(?P<name>[^/]+\.parquet)$")

SCHEMA = pa.schema([
    ("key", pa.string()), ("etag", pa.string()), ("size", pa.int64()),
    ("last_modified", pa.string()), ("cell", pa.string()), ("year", pa.int32()),
    ("month", pa.int32()), ("checksum", pa.string()), ("rows", pa.int64()),
    ("row_groups", pa.int32()), ("xmin", pa.float64()), ("ymin", pa.float64()),
    ("xmax", pa.float64()), ("ymax", pa.float64()), ("dt_min", pa.string()),
    ("dt_max", pa.string()), ("dims", pa.int32()),
])
CRC64NVME_PREFIX = "e50208"   # multihash code 0x0165 (crc64-nvme), 8 bytes


def client():
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config
    return boto3.client("s3", region_name="us-west-2",
                        config=Config(signature_version=UNSIGNED, retries={"max_attempts": 8,
                                                                          "mode": "adaptive"},
                                      max_pool_connections=32))


def href(key: str) -> str:
    return f"{HTTPS}/{key}"


def list_source(s3, cid: str) -> list[dict]:
    """Every Parquet file under the collection's prefix, from the bucket listing."""
    prefix = SOURCES[cid]["prefix"]
    out = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not key.endswith(".parquet"):
                continue
            m = KEY_RE.search(key)
            if not m or m["cellkey"] != SOURCES[cid]["cell"]:
                raise SystemExit(f"{cid}: unexpected key layout: {key}")
            out.append({"key": key, "etag": obj["ETag"].strip('"'), "size": obj["Size"],
                        "last_modified": obj["LastModified"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "cell": m["cell"], "year": int(m["year"]), "month": int(m["month"])})
    return out


def crc64nvme(s3, row: dict) -> str:
    resp = s3.head_object(Bucket=BUCKET, Key=row["key"], ChecksumMode="ENABLED",
                          IfMatch=row["etag"])
    if resp["ContentLength"] != row["size"]:
        raise SystemExit(f"{row['key']}: HEAD says {resp['ContentLength']} bytes, "
                         f"listing {row['size']}")
    crc = resp.get("ChecksumCRC64NVME")
    if not crc or resp.get("ChecksumType") != "FULL_OBJECT":
        return ""
    raw = base64.b64decode(crc)
    if len(raw) != 8:
        raise SystemExit(f"{row['key']}: CRC64NVME is {len(raw)} bytes")
    return CRC64NVME_PREFIX + raw.hex()


FOOTER_READ = 1 << 18   # bytes of the first ranged GET; a larger footer takes a second


def footer(s3, row: dict) -> pq.FileMetaData:
    """The Parquet footer, from one or two ranged GETs."""
    size = row["size"]
    want = min(size, FOOTER_READ)
    for _ in range(2):
        body = s3.get_object(Bucket=BUCKET, Key=row["key"], IfMatch=row["etag"],
                             Range=f"bytes={size - want}-{size - 1}")["Body"].read()
        if body[-4:] != b"PAR1":
            raise SystemExit(f"{row['key']}: not a Parquet file")
        flen = int.from_bytes(body[-8:-4], "little")
        if flen + 8 <= len(body):
            return pq.read_metadata(pa.BufferReader(b"PAR1" + body[-(flen + 8):]))
        want = min(size, flen + 8)
    raise SystemExit(f"{row['key']}: footer not read")


def stats(md: pq.FileMetaData, path: str):
    """(min, max) of a leaf column over every row group, or (None, None)."""
    names = [md.schema.column(i).path for i in range(md.num_columns)]
    if path not in names:
        return None, None
    idx = names.index(path)
    lo = hi = None
    for g in range(md.num_row_groups):
        st = md.row_group(g).column(idx).statistics
        if st is None or not st.has_min_max:
            return None, None
        lo = st.min if lo is None else min(lo, st.min)
        hi = st.max if hi is None else max(hi, st.max)
    return lo, hi


def vector_length(md: pq.FileMetaData, key: str) -> int:
    """Values per embedding: the leaf column's value count over the row count.

    Read from the footer, so a file whose vectors do not have the length its
    collection declares stops the sync instead of being published.
    """
    names = [md.schema.column(i).path for i in range(md.num_columns)]
    leaf = [i for i, n in enumerate(names) if n.startswith("embedding.")]
    if len(leaf) != 1 or md.num_rows == 0:
        raise SystemExit(f"{key}: no single embedding column, or no rows")
    values = sum(md.row_group(g).column(leaf[0]).num_values for g in range(md.num_row_groups))
    if values % md.num_rows:
        raise SystemExit(f"{key}: {values} embedding values over {md.num_rows} rows")
    return values // md.num_rows


def facts(s3, row: dict) -> dict:
    md = footer(s3, row)
    dims = vector_length(md, row["key"])
    if dims != SOURCES[row["cid"]]["dims"]:
        raise SystemExit(f"{row['key']}: vectors of {dims} values, the collection declares "
                         f"{SOURCES[row['cid']]['dims']}")
    xmin, _ = stats(md, "bbox.xmin")
    ymin, _ = stats(md, "bbox.ymin")
    _, xmax = stats(md, "bbox.xmax")
    _, ymax = stats(md, "bbox.ymax")
    tlo, thi = stats(md, "datetime")
    if None in (xmin, ymin, xmax, ymax):
        raise SystemExit(f"{row['key']}: no bbox statistics")

    def iso(t):
        if t is None:
            return None
        return t.strftime("%Y-%m-%dT%H:%M:%SZ") if hasattr(t, "strftime") else str(t)
    return {**row, "checksum": crc64nvme(s3, row), "rows": md.num_rows,
            "row_groups": md.num_row_groups, "xmin": xmin, "ymin": ymin, "xmax": xmax,
            "ymax": ymax, "dt_min": iso(tlo), "dt_max": iso(thi), "dims": dims}


def path_for(cid: str) -> Path:
    return FILES / f"{cid}.parquet"


def load(cid: str) -> list[dict]:
    p = path_for(cid)
    return pq.read_table(p).to_pylist() if p.exists() else []


def save(cid: str, rows: list[dict]) -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    clean = [{k: r.get(k) for k in SCHEMA.names} for r in sorted(rows, key=lambda r: r["key"])]
    tmp = path_for(cid).with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(clean, schema=SCHEMA), tmp, compression="zstd")
    os.replace(tmp, path_for(cid))


def refresh(cid: str, workers: int = 16, s3=None) -> dict:
    """List the source, ask only about new or changed files, and save.

    Returns {"added", "changed", "removed"}: lists of keys.
    """
    s3 = s3 or client()
    listed = list_source(s3, cid)
    if not listed:
        raise SystemExit(f"{cid}: the listing is empty; refusing to drop every file")
    known = {r["key"]: r for r in load(cid)}
    out, todo, added, changed = [], [], [], []
    for row in listed:
        old = known.get(row["key"])
        # A saved row without a checksum is asked again, so a rerun can recover it.
        if (old and old["etag"] == row["etag"] and old["size"] == row["size"]
                and old.get("checksum")):
            out.append({**old, "last_modified": row["last_modified"]})
            continue
        (changed if old else added).append(row["key"])
        todo.append({**row, "cid": cid})
    removed = sorted(set(known) - {r["key"] for r in listed})
    print(f"{cid}: {len(listed)} files listed; {len(added)} new, {len(changed)} changed, "
          f"{len(removed)} gone", flush=True)
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(facts, s3, r) for r in todo]
        for i, fut in enumerate(cf.as_completed(futs), 1):
            out.append(fut.result())
            if i % 2000 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} footers in {time.time() - t0:.0f} s", flush=True)
                if i % 10000 == 0:
                    save(cid, out)   # a crash resumes from here: saved rows are not asked again
    save(cid, out)
    return {"added": added, "changed": changed, "removed": removed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--collections", nargs="*", default=list(COLLECTIONS))
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args(argv)
    for cid in args.collections:
        refresh(cid, args.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
