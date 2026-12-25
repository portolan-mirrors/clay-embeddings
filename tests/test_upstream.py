#!/usr/bin/env python3
"""Offline tests of tools/upstream.py against a fake S3 client: the listing
diff of refresh(), the CRC64NVME read of crc64nvme(), the two-read footer and
the vector-length check of facts()."""
import base64
import datetime as dt
import io
import sys
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import upstream  # noqa: E402

failures = []
CID = "s2-scene-2560m-1024d"
PREFIX = upstream.SOURCES[CID]["prefix"]
DIMS = upstream.SOURCES[CID]["dims"]


def check(cond, message):
    if not cond:
        failures.append(message)


def parquet_bytes(dims: int, rows: int = 3) -> bytes:
    t = pa.table({
        "cell_id": [f"c{i}" for i in range(rows)],
        "datetime": pa.array([dt.datetime(2024, 6, 29, 18, 3, tzinfo=dt.timezone.utc)] * rows,
                             pa.timestamp("ms", tz="UTC")),
        "embedding": pa.array([[0.5] * dims for _ in range(rows)], pa.list_(pa.float32())),
        "bbox": pa.array([{"xmin": -105.3 + i, "ymin": 40.0, "xmax": -105.2 + i, "ymax": 40.1}
                          for i in range(rows)]),
    })
    buf = io.BytesIO()
    pq.write_table(t, buf)
    return buf.getvalue()


class Body:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data


class FakeS3:
    def __init__(self, objects, crc="AAECAwQFBgc=", ctype="FULL_OBJECT", head_size=None):
        self.objects = objects          # key -> (etag, bytes)
        self.crc, self.ctype, self.head_size = crc, ctype, head_size
        self.heads, self.gets = [], []

    def get_paginator(self, name):
        fake = self

        class P:
            def paginate(self, Bucket, Prefix):
                yield {"Contents": [
                    {"Key": k, "ETag": f'"{e}"', "Size": len(b),
                     "LastModified": dt.datetime(2026, 1, 26, tzinfo=dt.timezone.utc)}
                    for k, (e, b) in sorted(fake.objects.items()) if k.startswith(Prefix)]}
        return P()

    def head_object(self, Bucket, Key, ChecksumMode, IfMatch):
        self.heads.append(Key)
        etag, data = self.objects[Key]
        out = {"ContentLength": self.head_size or len(data), "ChecksumType": self.ctype}
        if self.crc:
            out["ChecksumCRC64NVME"] = self.crc
        return out

    def get_object(self, Bucket, Key, IfMatch, Range):
        self.gets.append((Key, Range))
        data = self.objects[Key][1]
        start, end = (int(x) for x in Range.removeprefix("bytes=").split("-"))
        return {"Body": Body(data[start:end + 1])}


def key(name):
    return f"{PREFIX}gzd=13T/year=2024/month=06/{name}.parquet"


with tempfile.TemporaryDirectory() as tmp:
    upstream.FILES = Path(tmp)
    good = parquet_bytes(DIMS)
    objects = {key("a"): ("e1-2", good), key("b"): ("e2-2", good), key("c"): ("e3-2", good)}
    s3 = FakeS3(objects)
    d = upstream.refresh(CID, workers=2, s3=s3)
    check(len(d["added"]) == 3 and not d["changed"] and not d["removed"], f"first refresh {d}")
    rows = {r["key"]: r for r in upstream.load(CID)}
    r = rows[key("a")]
    check(r["rows"] == 3 and r["dims"] == DIMS, f"facts {r['rows']} rows, {r['dims']} dims")
    check(abs(r["xmin"] + 105.3) < 1e-9 and abs(r["xmax"] + 103.2) < 1e-9, "bbox statistics")
    check(r["dt_min"] == "2024-06-29T18:03:00Z", f"datetime statistics {r['dt_min']}")
    check(r["checksum"] == "e50208" + "0001020304050607", f"checksum {r['checksum']}")

    # One unchanged, one changed, one new, one removed: only two are asked.
    objects2 = {key("a"): ("e1-2", good), key("b"): ("e9-2", good), key("d"): ("e4-2", good)}
    s3 = FakeS3(objects2)
    d = upstream.refresh(CID, workers=2, s3=s3)
    check(d == {"added": [key("d")], "changed": [key("b")], "removed": [key("c")]}, f"diff {d}")
    check(sorted(s3.heads) == sorted([key("b"), key("d")]), f"asked {s3.heads}")
    check({r["key"] for r in upstream.load(CID)} == set(objects2), "saved keys")

    # An empty listing never drops every file.
    try:
        upstream.refresh(CID, s3=FakeS3({}))
        failures.append("an empty listing was accepted")
    except SystemExit:
        pass

row = {"key": key("a"), "etag": "e1-2", "size": len(good), "cid": CID}
# crc64nvme: full-object value, composite or missing value, size mismatch.
check(upstream.crc64nvme(FakeS3({key("a"): ("e1-2", good)}), row).startswith("e50208"), "crc")
check(upstream.crc64nvme(FakeS3({key("a"): ("e1-2", good)}, ctype="COMPOSITE"), row) == "",
      "composite checksum accepted")
check(upstream.crc64nvme(FakeS3({key("a"): ("e1-2", good)}, crc=None), row) == "",
      "missing checksum accepted")
try:
    upstream.crc64nvme(FakeS3({key("a"): ("e1-2", good)}, head_size=1), row)
    failures.append("a size mismatch was accepted")
except SystemExit:
    pass
check(len(base64.b64decode("AAECAwQFBgc=")) == 8, "fixture")

# footer: a footer larger than the first read takes a second, exact read.
upstream.FOOTER_READ = 64
s3 = FakeS3({key("a"): ("e1-2", good)})
md = upstream.footer(s3, row)
check(md.num_rows == 3 and len(s3.gets) == 2, f"footer reads {s3.gets}")
upstream.FOOTER_READ = 1 << 18

# facts: vectors of another length stop the sync.
short = parquet_bytes(256)
try:
    upstream.facts(FakeS3({key("a"): ("e1-2", short)}), {**row, "size": len(short)})
    failures.append("256-value vectors accepted for a 1024-dimension collection")
except SystemExit:
    pass

for f in failures:
    print(f"FAIL {f}")
if failures:
    sys.exit(1)
print("upstream logic ok")
