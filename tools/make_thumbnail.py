"""Render each collection's framed 3:2 thumbnail over a light basemap.

The frame is the whole world at 1024 x 683 px in Web Mercator, centred on
12 degrees north, over the Esri World Light Gray canvas. On it, each
partition cell is drawn as the collection's default style draws it: filled by
its embeddings per month, with the style's steps and colours
(build_catalog.style_steps).

A render with less than 5 percent of the frame coloured fails, and the
previous thumbnail is kept.

    python tools/make_thumbnail.py s2-monthly-1280m-256d
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_catalog  # noqa: E402
import build_footprints  # noqa: E402
import build_index  # noqa: E402

W, H = build_catalog.THUMB_W, build_catalog.THUMB_H
HALF = 20037508.342789244
R = 6378137.0
CENTRE_LAT = build_catalog.THUMB_CENTRE_LAT
MIN_COVER = 0.05
BASEMAP = """<GDAL_WMS><Service name="TMS"><ServerUrl>https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/${z}/${y}/${x}</ServerUrl></Service>
<DataWindow><UpperLeftX>-20037508.34</UpperLeftX><UpperLeftY>20037508.34</UpperLeftY><LowerRightX>20037508.34</LowerRightX><LowerRightY>-20037508.34</LowerRightY><TileLevel>15</TileLevel><TileCountX>1</TileCountX><TileCountY>1</TileCountY><YOrigin>top</YOrigin></DataWindow>
<Projection>EPSG:3857</Projection><BlockSizeX>256</BlockSizeX><BlockSizeY>256</BlockSizeY><BandsCount>3</BandsCount></GDAL_WMS>"""


def frame() -> list[float]:
    cy = R * math.log(math.tan(math.pi / 4 + math.radians(CENTRE_LAT) / 2))
    half_h = HALF * H / W
    return [-HALF, cy - half_h, HALF, cy + half_h]


def basemap(bounds: list[float]) -> np.ndarray:
    import rasterio
    with tempfile.TemporaryDirectory() as tmpdir:
        wms = Path(tmpdir) / "basemap.xml"
        wms.write_text(BASEMAP)
        out = Path(tmpdir) / "frame.tif"
        subprocess.run(["gdalwarp", "-q", "-overwrite", "-t_srs", "EPSG:3857",
                        "-te", *map(str, bounds), "-ts", str(W), str(H), "-r", "bilinear",
                        str(wms), str(out)], check=True)
        with rasterio.open(out) as ds:
            return ds.read()[:3].transpose(1, 2, 0).astype(np.float32)


def to_px(lon: float, lat: float, bounds: list[float]) -> tuple[float, float]:
    lat = max(min(lat, 85.0), -85.0)
    x = R * math.radians(lon)
    y = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return ((x - bounds[0]) / (bounds[2] - bounds[0]) * W,
            (bounds[3] - y) / (bounds[3] - bounds[1]) * H)


def hex_rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def cells_layer(cid: str, bounds: list[float]) -> np.ndarray:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    steps = build_catalog.style_steps(cid)
    for feat in build_footprints.features(cid):
        colour = build_catalog.step_colour(feat["properties"]["per_month"], steps,
                                           build_catalog.RAMPS[cid])
        ring = feat["geometry"]["coordinates"][0]
        draw.polygon([to_px(x, y, bounds) for x, y in ring], fill=hex_rgb(colour) + (210,),
                     outline=(85, 85, 85, 160))
    return np.asarray(img).astype(np.float32)


def render(cid: str) -> Path:
    bounds = frame()
    base = basemap(bounds)
    layer = cells_layer(cid, bounds)
    alpha = layer[..., 3:4] / 255
    img = base * (1 - alpha) + layer[..., :3] * alpha
    cover = float((alpha[..., 0] > 0).mean())
    if cover < MIN_COVER:
        raise SystemExit(f"{cid}: only {cover:.0%} of the frame is coloured; "
                         "keeping the previous thumbnail")
    out = build_index.CATALOG / cid / "thumbnail.png"
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out, optimize=True)
    print(f"{cid}: {cover:.0%} of the frame coloured -> {out}")
    state = build_index.load_state(cid)
    state.pop("pending_thumbnail", None)
    state["thumbnail_sha256"] = build_index.sha256_file(out)
    build_index.write_json(build_index.STATE / f"{cid}.json", state)
    return out


def stale(cid: str) -> bool:
    """True when the thumbnail must be rendered: marked pending, or the file
    on disk is not the one the state records (a checkout behind the state)."""
    state = build_index.load_state(cid)
    path = build_index.CATALOG / cid / "thumbnail.png"
    return bool(state.get("pending_thumbnail") or not path.exists()
                or build_index.sha256_file(path) != state.get("thumbnail_sha256"))


def render_pending(cid: str) -> bool:
    if not stale(cid):
        return False
    render(cid)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("collections", nargs="+")
    args = ap.parse_args()
    for cid in args.collections:
        render(cid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
