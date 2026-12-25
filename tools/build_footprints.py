"""Build one collection's density tiles: one polygon per partition cell.

LGND partitions the files spatially: by two-character geohash (the monthly
products) or by MGRS grid zone designator (the scene product). Each cell
becomes one polygon (its exact geohash box, or its grid zone with the Norway
and Svalbard exceptions; see cell_box for zones 1 to 9) in a PMTiles layer named ``cells``, zooms 0 to 6.
The attributes, summed over every file of the cell in every period, are
what the styles colour by:

- ``cell``: the partition value, as in the path;
- ``embeddings``: rows in all its files (from the Parquet footers);
- ``months``: the number of distinct months with a file;
- ``per_month``: ``embeddings / months``, rounded;
- ``files`` and ``gb``: its file count and total size in GB (one decimal);
- ``first`` and ``last``: its first and last month, ``YYYY-MM``.

    python tools/build_footprints.py s2-monthly-1280m-256d
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index  # noqa: E402
import upstream  # noqa: E402

LAYER = "cells"
MAXZOOM = 6
BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"
BANDS = "CDEFGHJKLMNPQRSTUVWX"


def geohash_box(code: str) -> tuple[float, float, float, float]:
    lon, lat = [-180.0, 180.0], [-90.0, 90.0]
    even = True
    for ch in code.lower():
        bits = BASE32.index(ch)
        for shift in range(4, -1, -1):
            rng = lon if even else lat
            mid = (rng[0] + rng[1]) / 2
            if bits >> shift & 1:
                rng[0] = mid
            else:
                rng[1] = mid
            even = not even
    return lon[0], lat[0], lon[1], lat[1]


GZD_RE = re.compile(r"(\d{1,2})([C-HJ-NP-X])([A-HJ-NP-Z]?)")


def gzd_box(code: str) -> tuple[float, float, float, float]:
    m = GZD_RE.fullmatch(code.upper())
    if not m or (m[3] and len(m[1]) == 2):
        raise SystemExit(f"not a grid zone designator: {code!r}")
    zone, band = int(m[1]), m[2]
    if not 1 <= zone <= 60 or band not in BANDS:
        raise SystemExit(f"not a grid zone designator: {code!r}")
    i = BANDS.index(band)
    south = -80.0 + 8 * i
    north = 84.0 if band == "X" else south + 8
    west = -180.0 + 6 * (zone - 1)
    east = west + 6
    if band == "V" and zone == 31:
        east = 3.0
    elif band == "V" and zone == 32:
        west = 3.0
    elif band == "X" and zone in (31, 33, 35, 37):
        west, east = {31: (0, 9), 33: (9, 21), 35: (21, 33), 37: (33, 42)}[zone]
    elif band == "X" and zone in (32, 34, 36):
        raise SystemExit(f"grid zone {code} does not exist")
    return west, south, east, north


def cell_box(cid: str, cell: str, files: list[dict]):
    """The polygon of a partition cell.

    LGND partitions the scene product by "the first 3 digits of the MGRS
    tile". For zones 10 to 60 that is the grid zone designator. For zones 1
    to 9 it is the zone, the band and the 100 km column letter (``1GE``), a
    part of the grid zone: there the cell is the box of its files' chips,
    clipped to the grid zone, so that neighbouring cells barely overlap.
    """
    fw, fs = min(f["xmin"] for f in files), min(f["ymin"] for f in files)
    fe, fn = max(f["xmax"] for f in files), max(f["ymax"] for f in files)
    if upstream.SOURCES[cid]["cell"] != "gzd":
        w, s, e, n = geohash_box(cell)
    else:
        w, s, e, n = gzd_box(cell)
        if not (len(cell) == 2 or (len(cell) == 3 and cell[:2].isdigit())):
            w, s, e, n = max(w, fw), max(s, fs), min(e, fe), min(n, fn)
    # Chips on a cell's edge reach a little past it: widen the cell to hold
    # them, so the tiles' bounds hold all the data.
    return min(w, fw), min(s, fs), max(e, fe), max(n, fn)


def features(cid: str):
    cells: dict[str, dict] = {}
    for f in upstream.load(cid):
        c = cells.setdefault(f["cell"], {"embeddings": 0, "months": set(), "files": 0,
                                         "bytes": 0, "facts": []})
        c["facts"].append(f)
        c["embeddings"] += f["rows"]
        c["months"].add(f"{f['year']}-{f['month']:02d}")
        c["files"] += 1
        c["bytes"] += f["size"]
    for cell, c in sorted(cells.items()):
        w, s, e, n = cell_box(cid, cell, c["facts"])
        months = sorted(c["months"])
        props = {"cell": cell, "embeddings": c["embeddings"], "months": len(months),
                 "per_month": round(c["embeddings"] / len(months)), "files": c["files"],
                 "gb": round(c["bytes"] / 1e9, 1), "first": months[0], "last": months[-1]}
        ring = [[w, s], [e, s], [e, n], [w, n], [w, s]]
        yield {"type": "Feature", "properties": props,
               "geometry": {"type": "Polygon", "coordinates": [ring]}}


def header(path: Path) -> dict:
    """Bounds and centre of a PMTiles v3 header."""
    with path.open("rb") as handle:
        head = handle.read(127)
    if len(head) < 127 or head[:7] != b"PMTiles" or head[7] != 3:
        raise SystemExit(f"{path}: not a PMTiles v3 file")
    bounds = [v / 1e7 for v in struct.unpack("<4i", head[102:118])]
    centre_zoom = head[118]
    centre = [v / 1e7 for v in struct.unpack("<2i", head[119:127])]
    return {"bounds": bounds, "center": centre + [centre_zoom], "minzoom": head[100],
            "maxzoom": head[101]}


CENTRE = (10.0, 20.0, 1)   # lon, lat, zoom: the whole world, as the thumbnail frames it


def set_centre(path: Path, lon: float, lat: float, zoom: int) -> None:
    """Rewrite the centre of a PMTiles v3 header in place.

    tippecanoe puts the centre on the first tile at its maximum zoom, which
    opens a browser on one cell off the coast of Fiji.
    """
    with path.open("r+b") as f:
        h = bytearray(f.read(127))
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise SystemExit(f"{path}: not a PMTiles v3 file")
        h[118] = zoom
        h[119:123] = struct.pack("<i", round(lon * 1e7))
        h[123:127] = struct.pack("<i", round(lat * 1e7))
        f.seek(0)
        f.write(h)


def footprints_path(cid: str) -> Path:
    return build_index.CATALOG / cid / "cells.pmtiles"


def build(cid: str) -> dict:
    state_path = build_index.STATE / f"{cid}.json"
    state = build_index.load_state(cid)
    out = footprints_path(cid)
    out.parent.mkdir(parents=True, exist_ok=True)
    feats = list(features(cid))
    with tempfile.TemporaryDirectory() as tmpdir:
        src = Path(tmpdir) / "cells.geojsonl"
        src.write_text("".join(json.dumps(f, separators=(",", ":")) + "\n" for f in feats))
        tmp = Path(tmpdir) / "out.pmtiles"
        subprocess.run(["tippecanoe", "-q", "-o", str(tmp), "-l", LAYER, "-Z0", f"-z{MAXZOOM}",
                        "--no-feature-limit", "--no-tile-size-limit", "--no-simplification",
                        "--no-tiny-polygon-reduction", "--detect-shared-borders", "--force",
                        str(src)], check=True)
        set_centre(tmp, *CENTRE)
        shutil.move(str(tmp), str(out))
    per_month = sorted(f["properties"]["per_month"] for f in feats)
    info = {"features": len(feats), "layer": LAYER, **header(out),
            "per_month_quantiles": [per_month[int(q * (len(per_month) - 1))]
                                    for q in (0.2, 0.4, 0.6, 0.8)],
            "max_months": max(f["properties"]["months"] for f in feats),
            "size": out.stat().st_size, "sha256": build_index.sha256_file(out)}
    state["footprints"] = info
    state.pop("pending_footprints", None)
    build_index.write_json(state_path, state)
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("collections", nargs="+")
    args = ap.parse_args()
    for cid in args.collections:
        print(cid, build(cid), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
