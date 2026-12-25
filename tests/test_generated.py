#!/usr/bin/env python3
"""The generated tree is complete and matches its generator.

- Every collection has items, and every item (a year) has an ``index`` asset:
  a stac-geoparquet partition at ``index/year=<YYYY>/items.parquet`` with the
  columns stac-geoparquet needs (``stac_version``, ``assets``, ``bbox``,
  ``geometry`` and more). Where the partition is on disk (local runs, or a
  year CI rebuilt), its row count must equal the item's ``table:row_count``,
  its ids must be unique and every row must carry a checksum. A collection
  without items would need a collection-level data asset instead
  (PORTO-CORE-017, rashid PTL-COL-001); this catalog has none, so that case
  fails.
- The item links of each collection, the item files and the years of the
  sync state are the same set.
- Every collection declares its PMTiles as a ``visual`` asset beside the
  ``pmtiles`` link, and a 3:2 thumbnail.
- Rebuilding from the state rewrites no tracked file.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
STATE = ROOT / "work" / "state"
REQUIRED = {"type", "stac_version", "id", "assets", "bbox", "geometry", "collection", "links"}

failures = []


def check(cond: bool, message: str) -> None:
    if not cond:
        failures.append(message)


def has_collection_data(coll: dict) -> bool:
    return any("data" in (a.get("roles") or []) for a in coll.get("assets", {}).values())


root = json.loads((CATALOG / "catalog.json").read_text())
children = [link["href"] for link in root["links"] if link["rel"] == "child"]
check(len(children) == 3, f"expected 3 collections, found {len(children)}")
for href in children:
    cpath = (CATALOG / href).resolve()
    coll = json.loads(cpath.read_text())
    cid = coll["id"]
    items = [link["href"] for link in coll["links"] if link["rel"] == "item"]
    if not items:
        check(has_collection_data(coll), f"{cid}: no items and no collection-level data asset")
        continue
    state_path = STATE / f"{cid}.json"
    years = set(json.loads(state_path.read_text())["periods"]) if state_path.exists() else None
    files = {p.parent.name for p in cpath.parent.glob("*/*.json")
             if p.parent.name != "styles" and p.stem == p.parent.name}
    linked = {Path(h).stem for h in items}
    check(linked == files, f"{cid}: item links {sorted(linked)} != item files {sorted(files)}")
    if years is not None:
        check(linked == years, f"{cid}: item links {sorted(linked)} != state years {sorted(years)}")
    for h in items:
        ipath = (cpath.parent / h).resolve()
        it = json.loads(ipath.read_text())
        idx = it["assets"].get("index")
        check(idx is not None, f"{cid}/{h}: no index asset")
        if not idx:
            continue
        check(idx["href"] == f"../index/year={it['id']}/items.parquet",
              f"{cid}/{h}: index href {idx['href']}")
        part = (ipath.parent / idx["href"]).resolve()
        if part.exists():
            import pyarrow.parquet as pq
            t = pq.read_table(part)
            missing = REQUIRED - set(t.column_names)
            check(not missing, f"{part}: missing stac-geoparquet columns {sorted(missing)}")
            check(t.num_rows == idx["table:row_count"],
                  f"{part}: {t.num_rows} rows, item says {idx['table:row_count']}")
            ids = t.column("id").to_pylist()
            check(len(set(ids)) == len(ids), f"{part}: duplicate ids")
            sums = [a["embeddings"]["file:checksum"] for a in t.column("assets").to_pylist()]
            check(all(s and s.startswith("e50208") for s in sums), f"{part}: a row has no checksum")
            meta = pq.read_metadata(part).metadata or {}
            check(b"geo" in meta, f"{part}: no GeoParquet metadata")
    assets = coll["assets"]
    pm = [a for a in assets.values() if a["type"] == "application/vnd.pmtiles"]
    check(pm and "visual" in pm[0]["roles"], f"{cid}: no visual PMTiles asset")
    check(any(link["rel"] == "pmtiles" for link in coll["links"]), f"{cid}: no pmtiles link")
    thumb = assets.get("thumbnail")
    check(thumb is not None, f"{cid}: no thumbnail")
    if thumb:
        from PIL import Image
        w, h = Image.open(cpath.parent / thumb["href"]).size
        check(abs(w / h - 1.5) < 0.01, f"{cid}: thumbnail is {w}x{h}, not 3:2")

proc = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", "catalog/"],
                      cwd=ROOT, capture_output=True, text=True)
before = proc.stdout
subprocess.run([sys.executable, str(ROOT / "tools" / "build_catalog.py")], cwd=ROOT, check=True,
               capture_output=True)
after = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--",
                        "catalog/"], cwd=ROOT, capture_output=True, text=True).stdout
check(before == after, "rebuilding from the state changed the tree:\n" + after)

for f in failures:
    print(f"FAIL {f}")
if failures:
    sys.exit(1)
print("generated tree complete and reproducible")
