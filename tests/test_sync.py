#!/usr/bin/env python3
"""Unit tests of the sync logic, offline: key parsing, cell boxes, the
fingerprint, and the skip rule of build_index."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_footprints  # noqa: E402
import build_index  # noqa: E402
import upstream  # noqa: E402

failures = []


def check(cond, message):
    if not cond:
        failures.append(message)


# Key layout of each product.
m = upstream.KEY_RE.search("clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/"
                           "month=06/data_x.parquet")
check(m and m["cellkey"] == "gzd" and m["cell"] == "13T" and m["month"] == "06", "scene key")
m = upstream.KEY_RE.search("clay/lgnd-clay-v1-5-sentinel-2-l2a/aggregated/geohash_l2=9x/"
                           "year=2025/month=06/data_x.parquet")
check(m and m["cellkey"] == "geohash_l2" and m["cell"] == "9x", "aggregated key")
m = upstream.KEY_RE.search("clay/lgnd-embeddings/monthly-aggregated/model_version=v1.5/"
                           "collection=sentinel-2-l2a/chip_size=1280m/dims=256/geohash=03/"
                           "year=2018/month=01/74c605944eb8.parquet")
check(m and m["cellkey"] == "geohash" and m["cell"] == "03", "monthly key")
for cid, src in upstream.SOURCES.items():
    check(src["prefix"].startswith(src["product"] + "/"), f"{cid}: prefix outside its product")

# Cell boxes.
w, s, e, n = build_footprints.geohash_box("9x")
check(w <= -105.27 <= e and s <= 40.015 <= n, f"geohash 9x box {w, s, e, n}")
check(abs((e - w) - 11.25) < 1e-9 and abs((n - s) - 5.625) < 1e-9, "geohash-2 cell size")
check(build_footprints.gzd_box("13T") == (-108.0, 40.0, -102.0, 48.0), "gzd 13T")
check(build_footprints.gzd_box("32V")[0] == 3.0, "Norway exception")
check(build_footprints.gzd_box("33X") == (9, 72.0, 21, 84.0), "Svalbard exception")
check(build_footprints.gzd_box("1GE") == (-180.0, -48.0, -174.0, -40.0), "zone 1 partition")
try:
    build_footprints.gzd_box("13TE")
    failures.append("13TE should be refused")
except SystemExit:
    pass
try:
    build_footprints.gzd_box("34X")
    failures.append("34X should not exist")
except SystemExit:
    pass

# cell_box: a 1GE file past its zone is clipped; an antimeridian file and an
# outlying file do not stretch a grid zone; an edge chip widens it a little.
cid = "s2-scene-2560m-1024d"


def fact(xmin, ymin, xmax, ymax):
    return {"xmin": xmin, "ymin": ymin, "xmax": xmax, "ymax": ymax}


col = build_footprints.column_box("1GE")
check(-180.0 < col[0] < col[2] < -174.0 and col[1:4:2] == (-48.0, -40.0), f"1GE column {col}")
box = build_footprints.cell_box(cid, "1GE", [fact(-177.0, -44.3, -170.0, -43.4)])
check(box[0] == col[0] and box[2] == col[2] + build_footprints.MARGIN, f"1GE box {box}")
wc = build_footprints.cell_box(cid, "1WC", [fact(-179.9, 63.9, 179.9, 71.1)])
zone = build_footprints.gzd_box("1WC")
check(wc == build_footprints.column_box("1WC") and wc[2] - wc[0] < zone[2] - zone[0],
      f"1WC should be its column, narrower than the zone: {wc}")
for code in ("9XX", "1GE", "1WC", "4RA", "4RH", "7JA", "2JJ", "3XS"):
    cb, zb = build_footprints.column_box(code), build_footprints.gzd_box(code)
    check(cb[0] < cb[2] and zb[0] <= cb[0] and cb[2] <= zb[2], f"{code} column {cb} in {zb}")
check(build_footprints.column_box("9XX")[2] == -126.0, "9XX should end at the zone edge")
try:
    build_footprints.column_box("1GJ")
    failures.append("J is not a column letter of zone 1")
except SystemExit:
    pass
box = build_footprints.cell_box(cid, "13T", [fact(-160.0, 41.0, -150.0, 42.0)])
check(box == (-108.0, 40.0, -102.0, 48.0), f"outlying file stretched 13T: {box}")
box = build_footprints.cell_box(cid, "13T", [fact(-108.4, 39.9, -101.2, 47.0)])
check(box == (-108.4, 39.9, -101.2, 48.0), f"edge chips not held: {box}")
box = build_footprints.cell_box(cid, "13T", [fact(-109.9, 40.0, -102.0, 48.0)])
check(box[0] == -109.0, f"widening not bounded: {box}")
check(build_footprints.cell_box("s2-monthly-1280m-256d", "9x", []) ==
      build_footprints.geohash_box("9x"), "geohash cell without files")

# Fingerprint: order-free, moves with an ETag.
a = {"key": "a", "etag": "1", "size": 1}
b = {"key": "b", "etag": "2", "size": 2}
check(build_index.fingerprint([a, b]) == build_index.fingerprint([b, a]), "fingerprint order")
check(build_index.fingerprint([a, b]) != build_index.fingerprint([a, {**b, "etag": "3"}]),
      "fingerprint ignores an ETag change")

# build_index keeps an unchanged year and rebuilds a changed one.
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    build_index.CATALOG = tmp / "catalog"
    build_index.STATE = tmp / "state"
    upstream.FILES = tmp / "state" / "files"
    cid = "s2-scene-2560m-1024d"
    row = {"key": "clay/lgnd-clay-v1-5-sentinel-2-l2a/scene/gzd=13T/year=2024/month=06/d.parquet",
           "etag": "e-2", "size": 10, "last_modified": "2026-01-26T04:41:04Z", "cell": "13T",
           "year": 2024, "month": 6, "checksum": "e50208" + "00" * 8, "rows": 4,
           "row_groups": 1, "xmin": -106.0, "ymin": 40.0, "xmax": -105.0, "ymax": 41.0,
           "dt_min": "2024-06-29T18:02:59Z", "dt_max": "2024-06-29T18:02:59Z", "dims": 1024}
    upstream.save(cid, [row])
    check(build_index.build(cid) == ["2024"], "first build rebuilds 2024")
    check(build_index.build(cid) == [], "an unchanged year is rebuilt")
    upstream.save(cid, [{**row, "etag": "f-2"}])
    check(build_index.build(cid) == ["2024"], "a changed ETag is not rebuilt")
    upstream.save(cid, [{**row, "checksum": ""}])
    try:
        build_index.build(cid, force=True)
        failures.append("a row without checksum was accepted")
    except SystemExit:
        pass

# build_catalog.prune drops a year and a style the state no longer names,
# and keeps the rest.
import build_catalog  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    cdir = Path(tmp)
    for y in ("2024", "2025"):
        (cdir / y).mkdir()
        (cdir / y / f"{y}.json").write_text("{}")
    (cdir / "styles").mkdir()
    for k in ("embeddings-per-month", "old-style"):
        (cdir / "styles" / f"{k}.json").write_text("{}")
    (cdir / "index").mkdir()
    build_catalog.prune(cdir, {"2025"}, {"embeddings-per-month"})
    check(not (cdir / "2024").exists() and (cdir / "2025" / "2025.json").exists(), "prune years")
    check(sorted(p.stem for p in (cdir / "styles").glob("*.json")) == ["embeddings-per-month"],
          "prune styles")
    check((cdir / "index").exists(), "prune removed a non-year folder")

# common_month: scene has June and July 2024, aggregated only June: June wins.
with tempfile.TemporaryDirectory() as tmp:
    upstream.FILES = Path(tmp)
    base = {"etag": "e", "size": 1, "last_modified": "x", "cell": "13T", "year": 2024,
            "checksum": "e50208" + "00" * 8, "rows": 1, "row_groups": 1, "xmin": -106.0,
            "ymin": 39.0, "xmax": -105.0, "ymax": 41.0, "dt_min": None, "dt_max": None,
            "dims": 1024}
    upstream.save("s2-scene-2560m-1024d", [{**base, "key": "s/6", "month": 6},
                                           {**base, "key": "s/7", "month": 7}])
    upstream.save("s2-aggregated-2560m-1024d", [{**base, "key": "a/6", "month": 6}])
    sc, ag = build_catalog.common_month("s2-scene-2560m-1024d", "s2-aggregated-2560m-1024d",
                                        2024)
    check([f["key"] for f in sc] == ["s/6"] and [f["key"] for f in ag] == ["a/6"],
          f"common month {sc} {ag}")

# make_thumbnail.stale: a thumbnail that is not the one the state records is
# rendered again, so a recovery run never republishes an old image.
import make_thumbnail  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    build_index.CATALOG = Path(tmp) / "catalog"
    build_index.STATE = Path(tmp) / "state"
    c = "s2-scene-2560m-1024d"
    png = build_index.CATALOG / c / "thumbnail.png"
    png.parent.mkdir(parents=True)
    png.write_bytes(b"new")
    build_index.write_json(build_index.STATE / f"{c}.json",
                           {"collection": c, "periods": {},
                            "thumbnail_sha256": build_index.sha256_file(png)})
    check(not make_thumbnail.stale(c), "a current thumbnail is stale")
    png.write_bytes(b"old")
    check(make_thumbnail.stale(c), "an old thumbnail is not stale")

# tiles_complete: a state from an older generator (no quantiles) is rebuilt.
check(not build_catalog.tiles_complete({"footprints": {"per_month_quantiles": [1]}}),
      "tile facts without quantiles count as complete")
check(build_catalog.tiles_complete({"footprints": {k: 1 for k in build_catalog.TILE_KEYS}}),
      "complete tile facts count as incomplete")

# publish_state uploads every facts file before any JSON state.
import json as _json  # noqa: E402
import publish_state  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    sd = Path(tmp)
    (sd / "files").mkdir()
    for c in upstream.COLLECTIONS:
        (sd / f"{c}.json").write_text(_json.dumps({"collection": c, "periods": {"2024": {}}}))
        (sd / "files" / f"{c}.parquet").write_bytes(b"x")
    order = [p.suffix for p in publish_state.state_files(sd)]
    check(order == [".parquet"] * 3 + [".json"] * 3, f"state upload order {order}")

for f in failures:
    print(f"FAIL {f}")
if failures:
    sys.exit(1)
print("sync logic ok")
