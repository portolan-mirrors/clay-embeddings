"""Write every tracked file under catalog/ from the sync state.

The state (``work/state/<collection>.json``) holds what the tree needs: per
year, the counts, box, time range and partition checksum; per collection, the
density tiles. This script writes the root catalog, the collections, one item
per year, the styles and the README and AGENTS.md files. Nothing under
catalog/ is hand-written. The thumbnails are rendered by make_thumbnail.py and
the icon by icon.py; this script only declares them.

    python tools/build_catalog.py                    # from work/state/
    python tools/build_catalog.py --from-published   # fetch sync/ first (CI)
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_index  # noqa: E402
import upstream  # noqa: E402

CATALOG = build_index.CATALOG
STATE = build_index.STATE
SLUG = "clay-embeddings"
PUBLIC = build_index.PUBLIC
S3_PUBLIC = f"s3://us-west-2.opendata.source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = f"https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
ISSUE = "https://github.com/portolan-sdi/portolan-data/issues/173"
CONTACT = "nissim@radiant.earth"
SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
EXT = {
    "table": "https://stac-extensions.github.io/table/v1.2.0/schema.json",
    "partition": "https://schemas.portolan-sdi.org/incubating/partition/v1.0.0/schema.json",
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
    "web-map-links": "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json",
}
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/legalcode"
BASEMAP_URL = ("https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
               "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}")
BASEMAP_ATTR = "Esri, HERE, Garmin, (c) OpenStreetMap contributors"
RAMP = ["#ffffcc", "#a1dab4", "#41b6c4", "#2c7fb8", "#253494"]
MONTH_RAMP = ["#fee5d9", "#fcae91", "#fb6a4a", "#de2d26", "#a50f15"]
LGND_README = "https://data.source.coop/clay/lgnd-embeddings/README.md"
OLD_README = "https://data.source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a/README.md"
MONTHLY_README = "https://data.source.coop/clay/lgnd-embeddings/monthly-aggregated/README.md"
RASTERS = ("https://data.source.coop/clay/lgnd-embeddings/rasters/collection=sentinel-2-l2a/"
           "stac.parquet")
RASTERS_README = "https://data.source.coop/clay/lgnd-embeddings/rasters/README.md"
CLAY_SITE = "https://madewithclay.org/"
CLAY_DOCS = "https://clay-foundation.github.io/model/"
MAJOR_TOM = "https://huggingface.co/Major-TOM"
MAJOR_TOM_PAPER = "https://arxiv.org/abs/2402.12095"
ATTRIBUTION = ("Clay v1.5 embeddings by LGND (lgnd.ai), CC BY 4.0. "
               "Contains modified Copernicus Sentinel data.")

# Per collection: what it is. Every claim is from LGND's READMEs or measured.
META = {
    "s2-monthly-1280m-256d": {
        "title": "Clay v1.5 Sentinel-2 monthly embeddings, 1280 m chips, 256 dimensions",
        "short": "monthly, 1280 m, 256 dims",
        "product": "clay/lgnd-embeddings",
        "product_url": "https://source.coop/clay/lgnd-embeddings",
        "readme": MONTHLY_README,
        "what": ("one embedding per 1280 m Major TOM cell per month, deduplicated from "
                 "LGND's scene-level embeddings, for {months}"),
        "layout": "monthly-aggregated/model_version=v1.5/collection=sentinel-2-l2a/"
                  "chip_size=1280m/dims=256/geohash=<gh>/year=<YYYY>/month=<MM>/<hash>.parquet",
        "cell_doc": "two-character geohash",
        "chips_id": "Spatio-temporally unique id of the embedding.",
    },
    "s2-aggregated-2560m-1024d": {
        "title": "Clay v1.5 Sentinel-2 monthly embeddings, 2560 m chips, 1024 dimensions",
        "short": "monthly, 2560 m, 1024 dims",
        "product": "clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "product_url": "https://source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "readme": OLD_README,
        "what": ("one embedding per 2560 m Major TOM cell per month (the `aggregated` "
                 "product), for {months}"),
        "layout": "aggregated/geohash_l2=<gh>/year=<YYYY>/month=<MM>/data_<...>.parquet",
        "cell_doc": "two-character geohash",
        "chips_id": "Spatio-temporally unique id of the embedding. The same value as in the "
                    "scene product for the same chip.",
    },
    "s2-scene-2560m-1024d": {
        "title": "Clay v1.5 Sentinel-2 scene embeddings, 2560 m chips, 1024 dimensions",
        "short": "per scene, 2560 m, 1024 dims",
        "product": "clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "product_url": "https://source.coop/clay/lgnd-clay-v1-5-sentinel-2-l2a",
        "readme": OLD_README,
        "what": ("one embedding per 2560 m Major TOM cell per selected Sentinel-2 scene "
                 "(the `scene` product), for {months}"),
        "layout": "scene/gzd=<GZD>/year=<YYYY>/month=<MM>/data_<...>.parquet",
        "cell_doc": ("MGRS grid zone designator, such as `13T`. LGND takes \"the first 3 "
                     "digits\" of the MGRS tile, so for UTM zones 1 to 9 it also holds the "
                     "100 km column letter, such as `1GE`"),
        "chips_id": "Spatio-temporally unique id of the embedding.",
    },
}


# ----------------------------------------------------------------- helpers

def load_state(cid: str) -> dict:
    return build_index.load_state(cid)


def fmt(n: int) -> str:
    return f"{n:,}"


def tb(nbytes: int) -> str:
    return f"{nbytes / 1e12:.2f} TB" if nbytes >= 1e12 else f"{nbytes / 1e9:.1f} GB"


def link(rel, href, typ, title=None, **extra):
    out = {"rel": rel, "href": href, "type": typ}
    if title:
        out["title"] = title
    out.update(extra)
    return out


def sig2(x: float) -> int:
    """x rounded to two significant figures."""
    from math import floor, log10
    if x <= 0:
        return 0
    p = 10 ** (floor(log10(x)) - 1)
    return int(round(x / p) * p)


def style_steps(cid: str) -> list[int]:
    """The default style's four breaks: quintiles of embeddings per month, rounded."""
    q = load_state(cid)["footprints"]["per_month_quantiles"]
    steps = []
    for v in q:
        v = sig2(v)
        if steps and v <= steps[-1]:
            v = steps[-1] + 1
        steps.append(v)
    return steps


def step_colour(value: float, steps: list[int]) -> str:
    i = sum(value >= s for s in steps)
    return RAMP[i]


def month_steps(cid: str) -> list[int]:
    top = load_state(cid)["footprints"]["max_months"]
    if top <= 5:
        return list(range(2, top + 1))
    return sorted({max(2, round(top * f)) for f in (0.2, 0.4, 0.6, 0.8)})


def totals(state: dict) -> dict:
    ps = state["periods"].values()
    return {"files": sum(p["files"] for p in ps), "rows": sum(p["rows"] for p in ps),
            "bytes": sum(p["bytes"] for p in ps),
            "bbox": [min(p["bbox"][0] for p in ps), min(p["bbox"][1] for p in ps),
                     max(p["bbox"][2] for p in ps), max(p["bbox"][3] for p in ps)],
            "start": min(p["start"] for p in ps), "end": max(p["end"] for p in ps),
            "months": sum(len(p["months"]) for p in ps),
            "source_modified": max(p["source_modified"] for p in ps),
            "updated": max(p["updated"] for p in ps)}


def union(a: list[float], b: list[float]) -> list[float]:
    """The box holding both: the chips (a) and the partition cells drawn for them (b)."""
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def months_text(state: dict) -> str:
    """The months with files, in words: listed when few, else first to last with the count."""
    ms = sorted((int(y), m) for y, p in state["periods"].items() for m in p["months"])
    words = [f"{MONTH_NAMES[m - 1]} {y}" for y, m in ms]
    if len(words) <= 4:
        return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
    return f"{len(words)} months from {words[0]} to {words[-1]}"


def what(cid: str, state: dict) -> str:
    return META[cid]["what"].format(months=months_text(state))


def month_span(state: dict) -> str:
    ms = sorted(f"{y}-{m:02d}" for y, p in state["periods"].items() for m in p["months"])
    return f"{ms[0]} to {ms[-1]}" if len(ms) > 1 else ms[0]


BOULDER = (-105.27, 40.015)


def covering(cid: str, year: int | None = None) -> list[dict]:
    """The files of the newest month (or of ``year``) whose box holds central Boulder.

    A box is the envelope of a file's chips, and LGND splits a partition into
    several files, so more than one can hold the point; the recipes read all.
    """
    lon, lat = BOULDER
    hits = [f for f in upstream.load(cid)
            if f["xmin"] <= lon <= f["xmax"] and f["ymin"] <= lat <= f["ymax"]
            and (year is None or f["year"] == year)]
    if not hits:
        raise SystemExit(f"{cid}: no file covers {BOULDER}")
    newest = max((f["year"], f["month"]) for f in hits)
    return sorted((f for f in hits if (f["year"], f["month"]) == newest), key=lambda f: f["key"])


def common_month(a: str, b: str, year: int) -> tuple[list[dict], list[dict]]:
    """Files of both collections near Boulder in their newest common month of ``year``."""
    lon, lat = BOULDER

    def by_month(cid):
        out: dict[int, list[dict]] = {}
        for f in upstream.load(cid):
            if (f["year"] == year and f["xmin"] <= lon <= f["xmax"]
                    and f["ymin"] <= lat <= f["ymax"]):
                out.setdefault(f["month"], []).append(f)
        return out
    ma, mb = by_month(a), by_month(b)
    common = sorted(set(ma) & set(mb))
    if not common:
        raise SystemExit(f"{a} and {b} share no {year} month with files near Boulder")
    m = common[-1]
    return (sorted(ma[m], key=lambda f: f["key"]), sorted(mb[m], key=lambda f: f["key"]))


def sql_list(files: list[dict]) -> str:
    hrefs = [f"'{upstream.href(f['key'])}'" for f in files]
    if len(hrefs) == 1:
        return hrefs[0]
    return "[\n        " + ",\n        ".join(hrefs) + "\n    ]"


def index_url(cid: str, year: str) -> str:
    return f"{PUBLIC}/{cid}/index/year={year}/items.parquet"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n")


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def file_props(path: Path) -> dict:
    return {"file:size": path.stat().st_size,
            "file:checksum": "1220" + build_index.sha256_file(path)}


# ----------------------------------------------------------- table columns

def index_columns(cid: str) -> list[dict]:
    cell = upstream.SOURCES[cid]["cell"]
    return [
        {"name": "type", "type": "string", "description": "STAC object type, `Feature`."},
        {"name": "stac_version", "type": "string", "description": "`1.1.0`."},
        {"name": "stac_extensions", "type": "list<string>",
         "description": "The file and table extension schemas."},
        {"name": "id", "type": "string",
         "description": f"`<{cell}>_<YYYY>-<MM>_<file name without .parquet>`: unique per "
                        "upstream file. Written by this catalog; LGND has no item ids."},
        {"name": "geometry", "type": "geometry",
         "description": "Box of the chips in the file, from the row-group statistics of its "
                        "`bbox` column, in OGC:CRS84 longitude and latitude."},
        {"name": "bbox", "type": "struct<xmin, ymin, xmax, ymax>",
         "description": "Bounding box of `geometry` in degrees, the GeoParquet covering column."},
        {"name": "links", "type": "list<struct<href, rel, type>>",
         "description": "One `collection` link to this collection."},
        {"name": "collection", "type": "string", "description": f"`{cid}`."},
        {"name": "datetime", "type": "timestamp",
         "description": "Null: a file spans several acquisitions; see `start_datetime` and "
                        "`end_datetime`."},
        {"name": "start_datetime", "type": "timestamp",
         "description": "First acquisition time in the file (Parquet statistics of its "
                        "`datetime` column)."},
        {"name": "end_datetime", "type": "timestamp",
         "description": "Last acquisition time in the file."},
        {"name": cell, "type": "string",
         "description": f"LGND's spatial partition, a {META[cid]['cell_doc']}, as in the "
                        "file's path."},
        {"name": "year", "type": "int64", "description": "Year partition of the file's path."},
        {"name": "month", "type": "int64", "description": "Month partition of the file's path."},
        {"name": "table:row_count", "type": "int64",
         "description": "Number of embeddings (rows) in the file, from its Parquet footer."},
        {"name": "clay:chip_size_m", "type": "int64",
         "description": "Chip (Major TOM cell) size in metres."},
        {"name": "clay:dimensions", "type": "int64",
         "description": "Length of each embedding vector."},
        {"name": "clay:source_modified", "type": "string",
         "description": "LastModified of the file in LGND's bucket, ISO 8601 UTC."},
        {"name": "assets", "type": "struct",
         "description": "One asset, `embeddings`: `href` (LGND's GeoParquet file on "
                        "data.source.coop, linked in place), `type`, `roles`, `title`, "
                        "`file:size` (bytes) and `file:checksum` (the full-object CRC64NVME "
                        "that S3 holds for the file, as a multihash with code 0x0165)."},
    ]


UPSTREAM_COLUMNS = [
    ("chips_id", "string", None),
    ("cell_id", "string", "Spatially unique id of the Major TOM cell: a 32-character hex "
                          "string. LGND does not say how it is derived, and it is not the "
                          "Major TOM grid name (such as `433U_1006R`)."),
    ("rasters_id", "string", "LGND's internal id of the source raster."),
    ("stac_item_id", "string", "Id of the Sentinel-2 L2A scene in Element 84's Earth Search, "
                               "for example `S2B_13TDE_20240629_0_L2A`."),
    ("collection", "string", "`sentinel-2-l2a`."),
    ("datetime", "timestamp with time zone", "Acquisition time of the scene."),
    ("embedding", "list<float32>", None),
    ("bbox", "struct<xmin, ymin, xmax, ymax>", "Box of the chip, the GeoParquet covering."),
    ("geometry", "WKB polygon, OGC:CRS84", "Footprint of the chip."),
]


# ------------------------------------------------------------------ styles

def style_doc(cid: str, name: str, description: str, paint: dict) -> dict:
    return {
        "version": 8,
        "name": name,
        "metadata": {"description": description, "portolan:description": description},
        "sources": {
            "basemap": {"type": "raster", "tileSize": 256, "attribution": BASEMAP_ATTR,
                        "tiles": [BASEMAP_URL]},
            "cells": {"type": "vector", "url": f"pmtiles://{PUBLIC}/{cid}/cells.pmtiles",
                      "attribution": ATTRIBUTION},
        },
        "layers": [
            {"id": "basemap", "type": "raster", "source": "basemap"},
            {"id": "cells", "type": "fill", "source": "cells", "source-layer": "cells",
             "paint": paint},
        ],
    }


def styles(cid: str) -> dict[str, dict]:
    steps = style_steps(cid)
    expr = ["step", ["get", "per_month"], RAMP[0]]
    for s, c in zip(steps, RAMP[1:]):
        expr += [s, c]
    per_month = style_doc(
        cid, "Embeddings per month",
        "Each partition cell coloured by its embeddings per month (all its rows divided by "
        f"the months it has files for), in five classes with breaks at {', '.join(fmt(s) for s in steps)}. "
        "Cells with more land hold more chips, so the map shows where the embeddings are.",
        {"fill-color": expr, "fill-opacity": 0.8, "fill-outline-color": "#555555"})
    out = {"embeddings-per-month": per_month}
    msteps = month_steps(cid)
    if msteps:
        mexpr = ["step", ["get", "months"], MONTH_RAMP[0]]
        for s, c in zip(msteps, MONTH_RAMP[1:]):
            mexpr += [s, c]
        out["months-covered"] = style_doc(
            cid, "Months covered",
            "Each partition cell coloured by the number of months it has files for, with "
            f"breaks at {', '.join(str(s) for s in msteps)} months.",
            {"fill-color": mexpr, "fill-opacity": 0.8, "fill-outline-color": "#555555"})
    return out


# --------------------------------------------------------------- documents

def contacts() -> list[dict]:
    return [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
             "emails": [{"value": CONTACT}],
             "links": [link("about", HOSTING, "text/html")], "roles": ["host", "maintainer"]}]


def providers(cid: str) -> list[dict]:
    return [
        {"name": "LGND", "roles": ["producer", "processor", "licensor"], "url": "https://lgnd.ai/",
         "description": "Computed the Clay v1.5 embeddings from Sentinel-2 L2A scenes and "
                        f"publishes them in `{META[cid]['product']}` on Source Cooperative."},
        {"name": "Clay", "roles": ["producer"], "url": CLAY_SITE,
         "description": "Develops the open Clay foundation model whose v1.5 weights produced "
                        "the embeddings. The files sit in Clay's Source Cooperative account."},
        {"name": "Portolan Mirrors", "roles": ["host"], "url": HOSTING, "email": CONTACT,
         "description": "Maintains this catalog: the per-year indexes, the density tiles, the "
                        "STAC metadata and the documentation. It hosts none of LGND's files."},
    ]


def item(cid: str, year: str, p: dict) -> dict:
    b = p["bbox"]
    ring = [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]], [b[0], b[1]]]
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [EXT["file"], EXT["table"]],
        "id": year,
        "collection": cid,
        "bbox": b,
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "properties": {
            "title": f"{year}: index of {fmt(p['files'])} embedding files",
            "description": f"The {year} partition of the index: one stac-geoparquet row per "
                           f"GeoParquet file of LGND's, {fmt(p['files'])} files "
                           f"({tb(p['bytes'])}, {fmt(p['rows'])} embeddings, months "
                           f"{', '.join(f'{m:02d}' for m in p['months'])}) linked in place.",
            "datetime": None,
            "start_datetime": p["start"],
            "end_datetime": p["end"],
            "updated": p["updated"],
            "table:columns": index_columns(cid),
        },
        "assets": {
            "index": {
                "href": f"../index/year={year}/items.parquet",
                "type": build_index.PARQUET,
                "roles": ["data"],
                "title": f"Item index, {year} (stac-geoparquet)",
                "description": f"One row per embedding file of {year}, with its URL, size, "
                               "CRC64NVME checksum, box, time range and row count.",
                "table:row_count": p["files"],
                "table:primary_geometry": "geometry",
                "file:size": p["index"]["size"],
                "file:checksum": "1220" + p["index"]["sha256"],
            }
        },
        "links": [link("root", "../../catalog.json", "application/json"),
                  link("parent", "../collection.json", "application/json"),
                  link("collection", "../collection.json", "application/json")],
    }


def collection(cid: str, state: dict) -> dict:
    m = META[cid]
    src = upstream.SOURCES[cid]
    t = totals(state)
    fp = state["footprints"]
    cdir = CATALOG / cid
    assets = {
        "thumbnail": {"href": "./thumbnail.png", "type": "image/png", "roles": ["thumbnail"],
                      "title": "Embeddings per month",
                      "description": "The default style at the full extent, over a light "
                                     "basemap.", **file_props(cdir / "thumbnail.png")},
        "cells": {"href": "./cells.pmtiles", "type": "application/vnd.pmtiles",
                  "roles": ["visual"], "title": "Partition cells (PMTiles, density)",
                  "description": f"Vector tiles, layer `cells`, zooms 0 to {fp['maxzoom']}: "
                                 f"one polygon per partition cell ({fmt(fp['features'])}), "
                                 "with its embedding count, months, files and size.",
                  "file:size": fp["size"], "file:checksum": "1220" + fp["sha256"]},
    }
    for i, (key, doc) in enumerate(styles(cid).items()):
        path = cdir / "styles" / f"{key}.json"
        assets[f"style-{key}"] = {
            "href": f"./styles/{key}.json", "type": "application/vnd.mapbox.style+json",
            "roles": ["style", "default"] if i == 0 else ["style"], "title": doc["name"],
            "description": doc["metadata"]["portolan:description"], **file_props(path)}
    years = sorted(state["periods"])
    links = [
        link("root", "../catalog.json", "application/json"),
        link("parent", "../catalog.json", "application/json"),
        link("self", f"{PUBLIC}/{cid}/collection.json", "application/json"),
        link("describedby", "./README.md", "text/markdown", "Collection README"),
        link("agents", "./AGENTS.md", "text/markdown", "Collection agent guide"),
        link("license", LICENSE_URL, "text/html",
             "Creative Commons Attribution 4.0 International"),
        link("via", m["product_url"], "text/html",
             f"LGND's files on Source Cooperative ({m['product']})"),
        link("describedby", m["readme"], "text/markdown", "LGND's README for these files"),
        link("related", RASTERS, build_index.PARQUET,
             "LGND's STAC GeoParquet of the source Sentinel-2 scenes (join on stac_item_id)"),
        link("related", MAJOR_TOM, "text/html",
             "Major TOM on Hugging Face (the grid; not mirrored here, CC BY-SA 4.0)"),
        link("pmtiles", "./cells.pmtiles", "application/vnd.pmtiles", "Partition cells",
             **{"pmtiles:layers": ["cells"]}),
        link("alternate", f"{BROWSER}/{cid}/collection.json", "text/html",
             "Open in the Portolan data browser"),
        link("vcs", REPO, "text/html", "Source repository"),
        link("issues", f"{REPO}/issues", "text/html", "Issue tracker"),
        link("about", HOSTING, "text/html", f"portolan-mirrors/{SLUG} on Source Cooperative"),
    ]
    for other in upstream.COLLECTIONS:
        if other != cid:
            links.append(link("related", f"../{other}/collection.json", "application/json",
                              META[other]["title"]))
    for y in years:
        links.append(link("item", f"./{y}/{y}.json", "application/geo+json", y))
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, EXT["table"], EXT["partition"], EXT["file"],
                            EXT["contacts"], EXT["web-map-links"]],
        "id": cid,
        "title": m["title"],
        "description": (
            f"An index of LGND's [Clay v1.5]({CLAY_SITE}) Sentinel-2 L2A embeddings in "
            f"[{m['product']}]({m['product_url']}): {what(cid, state)}. {fmt(t['rows'])} embeddings "
            f"of {src['dims']} float32 values in {fmt(t['files'])} GeoParquet files "
            f"({tb(t['bytes'])}), {month_span(state)}. This catalog links the files in place "
            "and adds a stac-geoparquet index per year, with the row count, box and checksum "
            "of every file, and density tiles. Read [AGENTS.md](AGENTS.md) before you query."),
        "license": "CC-BY-4.0",
        "keywords": ["Sentinel-2", "embeddings", "foundation model", "Clay", "LGND",
                     "Major TOM", "similarity search", "GeoParquet"],
        "providers": providers(cid),
        "contacts": contacts(),
        "attribution": ATTRIBUTION,
        "extent": {"spatial": {"bbox": [union(t["bbox"], fp["bounds"])]},
                   "temporal": {"interval": [[t["start"], t["end"]]]}},
        "updated": t["updated"],
        "clay:source_updated": t["source_modified"],
        "partition:scheme": "hive",
        "partition:strategy": "attribute",
        "partition:keys": [{"name": "year", "type": "int64",
                            "description": "Year of the files' own `year` partition. The "
                                           "index rows also carry it as a column."}],
        "partition:file_count": len(years),
        "partition:glob": f"{S3_PUBLIC}/{cid}/index/year=*/items.parquet",
        "table:row_count": t["files"],
        "table:primary_geometry": "geometry",
        "table:columns": index_columns(cid),
        "item_assets": {"index": {"type": build_index.PARQUET, "roles": ["data"],
                                  "title": "Item index partition (stac-geoparquet)"}},
        "assets": assets,
        "links": links,
    }


def two_thousand_five_sixty(states: dict) -> str:
    """The 2560 m collections' months, said once when they agree."""
    agg = months_text(states["s2-aggregated-2560m-1024d"])
    scene = months_text(states["s2-scene-2560m-1024d"])
    if agg == scene:
        return f"monthly and per scene at 2560 m with 1024 dimensions, {agg}"
    return (f"monthly at 2560 m with 1024 dimensions, {agg}; per scene at 2560 m with 1024 "
            f"dimensions, {scene}")


def root_catalog(states: dict) -> dict:
    links = [
        link("root", "./catalog.json", "application/json", "Clay v1.5 embeddings (LGND)"),
        link("self", f"{PUBLIC}/catalog.json", "application/json"),
        link("describedby", "./README.md", "text/markdown", "Catalog README"),
        link("agents", "./AGENTS.md", "text/markdown", "Catalog agent guide"),
        link("icon", "./_assets/icon.png", "image/png", "Clay embeddings mirror icon"),
        link("via", "https://source.coop/clay", "text/html",
             "Clay's account on Source Cooperative"),
        link("describedby", LGND_README, "text/markdown", "LGND's README for lgnd-embeddings"),
        link("related", MAJOR_TOM, "text/html",
             "Major TOM on Hugging Face (not mirrored, CC BY-SA 4.0)"),
        link("license", LICENSE_URL, "text/html",
             "Creative Commons Attribution 4.0 International"),
        link("alternate", f"{BROWSER}/catalog.json", "text/html",
             "Open in the Portolan data browser"),
        link("vcs", REPO, "text/html", "Source repository"),
        link("issues", f"{REPO}/issues", "text/html", "Issue tracker"),
        link("about", HOSTING, "text/html", f"portolan-mirrors/{SLUG} on Source Cooperative"),
    ]
    for cid in upstream.COLLECTIONS:
        links.append(link("child", f"./{cid}/collection.json", "application/json",
                          META[cid]["title"]))
    rows = sum(totals(s)["rows"] for s in states.values())
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, EXT["contacts"]],
        "id": SLUG,
        "title": "Clay v1.5 Sentinel-2 embeddings (LGND)",
        "description": (
            f"A Portolan catalog of the [Clay v1.5]({CLAY_SITE}) Sentinel-2 L2A embeddings "
            "that [LGND](https://lgnd.ai/) publishes on Source Cooperative, CC BY 4.0: "
            f"{fmt(rows)} vectors on the Major TOM grid in three collections (monthly at 1280 m "
            f"with 256 dimensions, {months_text(states['s2-monthly-1280m-256d'])}; "
            f"{two_thousand_five_sixty(states)}). LGND's GeoParquet files stay where they "
            "are. This catalog adds a stac-geoparquet index per year, checksums, density maps "
            "and documentation. Read [AGENTS.md](AGENTS.md) before you query."),
        "keywords": ["Sentinel-2", "embeddings", "foundation model", "Clay", "LGND",
                     "Major TOM", "GeoParquet", "STAC"],
        "contacts": contacts(),
        "updated": max(totals(s)["updated"] for s in states.values()),
        "links": links,
    }


# ------------------------------------------------------------- markdown

def header_links(path: str) -> str:
    return (f"[Open in data browser]({BROWSER}/{path}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def collection_readme(cid: str, state: dict) -> str:
    m = META[cid]
    src = upstream.SOURCES[cid]
    t = totals(state)
    years = sorted(state["periods"])
    y0 = years[-1]
    ex = covering(cid)
    rows = "\n".join(
        f"| {y} | {', '.join(f'{x:02d}' for x in p['months'])} | {fmt(p['files'])} | "
        f"{fmt(p['rows'])} | {tb(p['bytes'])} | [items.parquet]({index_url(cid, y)}) |"
        for y, p in sorted(state["periods"].items()))
    cols = "\n".join(
        f"| `{n}` | {ty} | {m['chips_id'] if n == 'chips_id' else (f'{src['dims']} float32 values, the Clay v1.5 embedding' if n == 'embedding' else d)} |"
        for n, ty, d in UPSTREAM_COLUMNS)
    style_rows = "\n".join(
        f"| {doc['name']}{' (default)' if i == 0 else ''} | {doc['metadata']['description']} |"
        for i, doc in enumerate(styles(cid).values()))
    scene_note = ""
    if cid == "s2-scene-2560m-1024d":
        scene_note = (
            "\n- LGND: \"For each MGRS tile, we embed the minimum number of scenes required to "
            "provide maximum spatial coverage while minimizing cloud cover\" "
            f"([README]({OLD_README})). A cell can have more than one row in a month, one per "
            "scene that covers it.")
    if cid == "s2-monthly-1280m-256d":
        extra_limits = (
            "\n- LGND's `lgnd-embeddings` also has a `chip_size=2560m/dims=1024` partition "
            "(June 2024 and June 2025, 972 files). The 12 of them this mirror sampled hold "
            "256-value vectors and a null `chips_id`, not what the path says, so this catalog "
            "leaves it out. The 1024-value "
            "2560 m embeddings are in the [aggregated](../s2-aggregated-2560m-1024d/README.md) "
            "and [scene](../s2-scene-2560m-1024d/README.md) collections."
            "\n- The `scene-level/` folder of `lgnd-embeddings` is \"COMING SOON\" in LGND's "
            "README and was still being written in December 2026, so it is not indexed.")
    else:
        extra_limits = (
            f"\n- `{m['product']}` is unlisted on Source Cooperative. LGND's README there says "
            "\"the LGND team plans to fix these data gaps and push embeddings for more time "
            "steps\"; its newer public product is "
            "[lgnd-embeddings](https://source.coop/clay/lgnd-embeddings), indexed in "
            "[s2-monthly-1280m-256d](../s2-monthly-1280m-256d/README.md).")
    return f"""# {m['title']}

{header_links(f'{cid}/collection.json')}

An index of LGND's [Clay v1.5]({CLAY_SITE}) embeddings of Sentinel-2 L2A imagery in
[{m['product']}]({m['product_url']}): {what(cid, state)}. Each embedding is a vector of
{src['dims']} float32 values for one {src['chip_m']} m chip of the
[Major TOM]({MAJOR_TOM_PAPER}) grid. In all, {fmt(t['rows'])} embeddings in
{fmt(t['files'])} GeoParquet files ({tb(t['bytes'])}), {month_span(state)}. The files stay in
LGND's bucket. This catalog adds a stac-geoparquet index per year, with every file's row count,
box and checksum, and density tiles. Read [AGENTS.md](AGENTS.md) before you query.

![Embeddings per month](thumbnail.png)

## What the data is

An embedding is a vector that a neural network computes for a small patch of an image. Patches
that look alike get vectors that are close together, so the vectors support "find more places
like this one" searches and small classifiers without running a model. LGND ran the open
[Clay v1.5]({CLAY_DOCS}) foundation model over Sentinel-2 L2A scenes from the AWS
`sentinel-cogs` bucket ([LGND's README]({OLD_README})).

| Year | Months | Files | Embeddings | Size | Index |
|---|---|---:|---:|---:|---|
{rows}

LGND's layout under `{m['product']}/`: `{m['layout']}`. The spatial partition is a
{m['cell_doc']}.

## The embedding files

GeoParquet 1.1, ZSTD, Hilbert-ordered, with a `bbox` covering column (LGND's README and the
files' own footers). The columns:

| Column | Type | Meaning |
|---|---|---|
{cols}

DuckDB reads `embedding` as `FLOAT[]`. Cast it to `FLOAT[{src['dims']}]` for the array
functions. The vectors are raw model outputs: use cosine similarity, or normalise first.

## Find and read embeddings

The index says which files cover a place. Files near Boulder, Colorado, in {y0}:

```sql
SET enable_progress_bar = false;
SELECT id, "table:row_count" AS embeddings, assets.embeddings.href AS file
FROM read_parquet('{index_url(cid, y0)}')
WHERE bbox.xmin < -105.2 AND bbox.xmax > -105.3 AND bbox.ymin < 40.05 AND bbox.ymax > 40.0
ORDER BY id;
```

Then read only the chips you need from the newest month's files. DuckDB uses the `bbox` statistics to skip
row groups:

```sql
SET enable_progress_bar = false;
SELECT cell_id, stac_item_id, datetime, len(embedding) AS dims
FROM read_parquet({sql_list(ex)})
WHERE bbox.xmin > -105.3 AND bbox.xmax < -105.2 AND bbox.ymin > 40.0 AND bbox.ymax < 40.05
LIMIT 5;
```

[AGENTS.md](AGENTS.md) has a similarity search and the join on `cell_id`.

## Styles

| Style | What it shows |
|---|---|
{style_rows}

## Licence and attribution

[CC BY 4.0]({LICENSE_URL}), per LGND's README: "This product is licensed under CC BY 4.0".
Credit "{ATTRIBUTION}"

## Known limitations

- `cell_id` is a 32-character hex id, not the Major TOM grid name, and LGND does not say how it
  is built. It joins rows of the same chip size within LGND's products, but not to Major TOM's
  own `grid_cell` column. Join to Major TOM by geometry instead.
- Upstream files are linked in place: if LGND replaces one, its `file:checksum` here is stale
  until the next weekly sync.{scene_note}{extra_limits}

## Provenance

Built by [`tools/`]({REPO}/tree/main/tools) from an anonymous listing of
`s3://us-west-2.opendata.source.coop/{src['prefix']}`, a HEAD request per file for its
CRC64NVME checksum, and a read of every file's Parquet footer (row count, `bbox` and
`datetime` statistics). A [weekly sync]({REPO}/blob/main/.github/workflows/sync.yml) repeats
the listing and rereads only files whose ETag or size changed. Tracking issue:
[portolan-data#173]({ISSUE}).
"""


def collection_agents(cid: str, state: dict) -> str:
    src = upstream.SOURCES[cid]
    years = sorted(state["periods"])
    y0 = years[-1]
    cell = src["cell"]
    t = totals(state)
    mean_mb = t["bytes"] / t["files"] / 1e6
    ex = covering(cid)
    cell_note = ("It is the same value for the same cell in the 2560 m scene and aggregated "
                 "collections." if src["chip_m"] == 2560 else
                 "The 2560 m collections use another grid, so their `cell_id` values differ.")
    return f"""# AGENTS.md: {cid}

Every claim here is from LGND's READMEs or measured from the files.

## Layout

- One item per year, `<YYYY>/<YYYY>.json`, whose `index` asset is
  `index/year=<YYYY>/items.parquet`: stac-geoparquet, one row per LGND file.
- Years: {', '.join(years)}. Glob all of them with
  `{S3_PUBLIC}/{cid}/index/year=*/items.parquet` and `hive_partitioning = true`.
- LGND's files stay in their bucket, at `assets.embeddings.href`
  (`https://data.source.coop/{src['prefix']}...`). The `{cell}`, `year` and `month` columns of
  the index are the partition values of that path.

## Join keys

- Index to files: `assets.embeddings.href`, one file per row.
- `cell_id` (in the files) identifies a {src['chip_m']} m Major TOM cell. {cell_note} It is
  opaque: not the Major TOM grid name.
- `stac_item_id` is the Earth Search Sentinel-2 L2A item id. It joins
  [LGND's scene table]({RASTERS}) (`id` column; [README]({RASTERS_README})) for the scene's
  footprint and COG URLs.
- LGND publishes each chip size and dimension as its own configuration. Do not compare
  vectors across them.

## CRS

WGS 84 longitude and latitude (OGC:CRS84 in the files' `geo` metadata). `bbox` is in degrees.

## Quirks

- `embedding` is `FLOAT[]` in DuckDB. Cast to `FLOAT[{src['dims']}]` before
  `array_cosine_similarity`.
- A file averages {mean_mb:.0f} MB. Filter on `bbox` and select only the columns you need.
- `datetime` in the index is null; `start_datetime` and `end_datetime` bound the file's
  acquisitions.
- `file:checksum` is a CRC64NVME multihash (`e50208` + 8 bytes), the full-object checksum S3
  stores. `aws s3api head-object --checksum-mode ENABLED` shows the same value in base64.

## Recipes

Files and embeddings per year:

```sql
SET enable_progress_bar = false;
SELECT year, count(*) AS files, sum("table:row_count") AS embeddings
FROM read_parquet('{index_url(cid, y0)}')
GROUP BY year;
```

Similarity search: the five chips near Boulder most like the one nearest the city centre,
in {ex[0]['year']}-{ex[0]['month']:02d}, the newest month with files that cover it:

```sql
SET enable_progress_bar = false;
WITH chips AS (
    SELECT cell_id, (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat,
           embedding::FLOAT[{src['dims']}] AS v
    FROM read_parquet({sql_list(ex)})
    WHERE bbox.xmin > -105.6 AND bbox.xmax < -104.9 AND bbox.ymin > 39.8 AND bbox.ymax < 40.3
),
q AS (SELECT cell_id, v FROM chips ORDER BY abs(lon + 105.27) + abs(lat - 40.015) LIMIT 1)
SELECT chips.cell_id, round(chips.lon, 3) AS lon, round(chips.lat, 3) AS lat,
       round(array_cosine_similarity(chips.v, q.v), 4) AS similarity
FROM chips, q
WHERE chips.cell_id <> q.cell_id
ORDER BY similarity DESC
LIMIT 5;
```

`tests/test_doc_queries.py` runs every query in these documents against the publication.
"""


def root_readme(states: dict) -> str:
    scene, agg = common_month("s2-scene-2560m-1024d", "s2-aggregated-2560m-1024d", 2024)
    scene_href, agg_href = sql_list(scene), sql_list(agg)
    when = f"{MONTH_NAMES[scene[0]['month'] - 1]} 2024"
    rows = "\n".join(
        f"| [{META[c]['title']}]({BROWSER}/{c}/collection.json) | {month_span(s)} | "
        f"{fmt(totals(s)['files'])} | {fmt(totals(s)['rows'])} | {tb(totals(s)['bytes'])} | "
        f"[README]({c}/README.md) · [AGENTS.md]({c}/AGENTS.md) |"
        for c, s in states.items())
    return f"""# Clay v1.5 Sentinel-2 embeddings (LGND)

{header_links('catalog.json')}

A [Portolan](https://www.portolan-sdi.org/) catalog of the [Clay v1.5]({CLAY_SITE}) Sentinel-2
L2A embeddings that [LGND](https://lgnd.ai/) computes and publishes in
[Clay's account](https://source.coop/clay) on Source Cooperative. Each embedding is a vector for
one chip of the [Major TOM]({MAJOR_TOM_PAPER}) grid. LGND's GeoParquet files stay where they
are. This catalog adds a stac-geoparquet index per year that DuckDB can query, the size, row
count, box and checksum of every file, density maps and documentation. Read
[AGENTS.md](AGENTS.md) before you query.

| Collection | Months | Files | Embeddings | Size | Docs |
|---|---|---:|---:|---:|---|
{rows}

## What is not here, and why

- **Major TOM** ([Hugging Face]({MAJOR_TOM}), CC BY-SA 4.0) is not copied. Its Core image sets
  hold tens of TB. The collections link it for reference.
- In `lgnd-embeddings`' `chip_size=2560m/dims=1024` partition, the 12 files sampled hold
  256-value vectors, not 1024, and no `chips_id`, so it is left out. Its `scene-level/` folder is not released yet.
- [Clay v0 embeddings](https://source.coop/clay/clay-model-v0-embeddings) (ODC-BY) and the
  [Clay v1.5 NAIP embeddings](https://source.coop/clay/clay-v1-5-naip-2) are outside the scope
  of [portolan-data#173]({ISSUE}).

## Join on the grid cell

`cell_id` is the Major TOM cell id in all of LGND's files. Within the 2560 m products it joins
the per-scene rows to the monthly rows of the same chip. Near Boulder, Colorado, in {when}:

```sql
SET enable_progress_bar = false;
WITH scene AS (
    SELECT cell_id, stac_item_id, datetime
    FROM read_parquet({scene_href})
    WHERE bbox.xmin > -105.4 AND bbox.xmax < -105.1 AND bbox.ymin > 39.9 AND bbox.ymax < 40.1
),
monthly AS (
    SELECT cell_id, stac_item_id, datetime
    FROM read_parquet({agg_href})
    WHERE bbox.xmin > -105.4 AND bbox.xmax < -105.1 AND bbox.ymin > 39.9 AND bbox.ymax < 40.1
)
SELECT s.cell_id, s.stac_item_id AS scene, m.stac_item_id AS chosen_for_month,
       s.stac_item_id = m.stac_item_id AS same_scene
FROM scene s JOIN monthly m USING (cell_id)
ORDER BY s.cell_id, scene;
```

`cell_id` is a 32-character hex id, not Major TOM's `grid_cell` name such as `433U_1006R`, and
LGND does not document how it is built. A join to Major TOM's own tables therefore has to go
through geometry.

## Licence

All three collections are [CC BY 4.0]({LICENSE_URL}). Credit "{ATTRIBUTION}"

## How this mirror stays current

A [weekly workflow]({REPO}/blob/main/.github/workflows/sync.yml) lists LGND's three prefixes
anonymously. It rereads the footer and checksum of new or changed files only, and rebuilds a
year's index only when its files changed. Contact: [{CONTACT}](mailto:{CONTACT}).
"""


def root_agents(states: dict) -> str:
    lines = "\n".join(
        f"- [{c}]({c}/AGENTS.md): {META[c]['short']}, {month_span(s)}."
        for c, s in states.items())
    return f"""# AGENTS.md: Clay v1.5 embeddings mirror

Every claim here is from LGND's READMEs or measured from the files.

## What this catalog holds

Three collections of LGND's Clay v1.5 Sentinel-2 L2A embeddings, each indexed by year:

{lines}

Root: `{PUBLIC}/catalog.json`.

## How to read it

The indexes are stac-geoparquet. Read one year over HTTPS, or every year of every collection
with an `s3://` glob:

```sql
SET enable_progress_bar = false;
SET s3_region = 'us-west-2';
SELECT collection, year, count(*) AS files, sum("table:row_count") AS embeddings
FROM read_parquet('{S3_PUBLIC}/*/index/year=*/items.parquet', hive_partitioning = true, union_by_name = true)
GROUP BY ALL
ORDER BY ALL;
```

Each row's `assets.embeddings.href` is LGND's GeoParquet file on `data.source.coop`. The files
are public, answer cross-origin Range requests, and need no credentials.

## Join keys

`cell_id` joins rows of the same chip size across LGND's products (scene and monthly at
2560 m). `stac_item_id` joins LGND's scene table. See [README.md](README.md#join-on-the-grid-cell)
for a tested query.

## Quirks

- Never compare vectors of different chip sizes or dimensions.
- `embedding` is `FLOAT[]`; cast to the fixed size before the array functions.
- `datetime` in the index is null; use `start_datetime` and `end_datetime`.
"""


# ------------------------------------------------------------------ build

def prune(cdir: Path, years: set[str], style_keys: set[str]) -> None:
    """Delete the item folders and styles the state no longer names.

    Only generated files: a year folder holding exactly ``<YYYY>.json``, and
    a ``styles/<key>.json`` this generator would write.
    """
    import shutil
    for d in cdir.iterdir() if cdir.exists() else []:
        if (d.is_dir() and d.name.isdigit() and len(d.name) == 4 and d.name not in years
                and {p.name for p in d.iterdir()} <= {f"{d.name}.json"}):
            shutil.rmtree(d)
    for f in (cdir / "styles").glob("*.json"):
        if f.stem not in style_keys:
            f.unlink()


def download_published() -> list[str]:
    got = []
    STATE.mkdir(parents=True, exist_ok=True)
    for cid in upstream.COLLECTIONS:
        url = f"{PUBLIC}/sync/{cid}.json"
        with urllib.request.urlopen(url, timeout=120) as resp:
            (STATE / f"{cid}.json").write_bytes(resp.read())
        got.append(url)
        furl = f"{PUBLIC}/sync/files/{cid}.parquet"
        (STATE / "files").mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(furl, timeout=300) as resp:
            (STATE / "files" / f"{cid}.parquet").write_bytes(resp.read())
        got.append(furl)
    return got


def build() -> None:
    states = {cid: load_state(cid) for cid in upstream.COLLECTIONS}
    for cid, s in states.items():
        if not s.get("periods") or not s.get("footprints"):
            raise SystemExit(f"{cid}: state incomplete; run tools/sync.py")
    for cid, state in states.items():
        cdir = CATALOG / cid
        docs = styles(cid)
        for key, doc in docs.items():
            write_json(cdir / "styles" / f"{key}.json", doc)
        for y, p in state["periods"].items():
            write_json(cdir / y / f"{y}.json", item(cid, y, p))
        prune(cdir, set(state["periods"]), set(docs))
        write_json(cdir / "collection.json", collection(cid, state))
        write_text(cdir / "README.md", collection_readme(cid, state))
        write_text(cdir / "AGENTS.md", collection_agents(cid, state))
    write_json(CATALOG / "catalog.json", root_catalog(states))
    write_text(CATALOG / "README.md", root_readme(states))
    write_text(CATALOG / "AGENTS.md", root_agents(states))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true",
                    help="replace work/state/ with the published sync/ files first")
    args = ap.parse_args()
    if args.from_published:
        try:
            print("downloaded:", download_published())
        except urllib.error.URLError as exc:
            raise SystemExit(f"could not fetch the published state: {exc}")
    build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
