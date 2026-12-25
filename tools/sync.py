"""Bring the catalog up to date with LGND's bucket, rebuilding only what changed.

1. List each collection's prefix anonymously and read the footer and
   checksum of new or changed files only (tools/upstream.py).
2. Rebuild the index of each year whose files moved (tools/build_index.py).
3. Rebuild the density tiles and thumbnail of a collection that changed.
4. Regenerate the tracked tree (tools/build_catalog.py).

With --from-published it first replaces work/state/ with the state the
published catalog was built from (``sync/`` in the bucket), which is how CI
runs. It writes work/sync/summary.json and, under GitHub Actions, the
``changed`` output.

    python tools/sync.py [--from-published] [--force]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_catalog  # noqa: E402
import build_footprints  # noqa: E402
import build_index  # noqa: E402
import make_thumbnail  # noqa: E402
import upstream  # noqa: E402

SUMMARY = build_index.ROOT / "work" / "sync" / "summary.json"


def tracked_drift() -> list[str]:
    """Paths under catalog/ that differ from the git checkout."""
    import subprocess
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--",
                          "catalog/"], cwd=build_index.ROOT, capture_output=True, text=True,
                         check=True).stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def run(from_published: bool = False, force: bool = False, workers: int = 16) -> dict:
    if from_published:
        print("downloaded:", build_catalog.download_published(), flush=True)
    s3 = upstream.client()
    summary = {"rebuilt": {}, "files": {}}
    for cid in upstream.COLLECTIONS:
        diff = upstream.refresh(cid, workers, s3)
        summary["files"][cid] = {k: len(v) for k, v in diff.items()}
        years = build_index.build(cid, force)
        if years:
            summary["rebuilt"][cid] = years
        state = build_index.load_state(cid)
        # Tile facts written by an older generator lack keys the styles read.
        if state.get("pending_footprints") or not build_catalog.tiles_complete(state):
            build_footprints.build(cid)
            summary["rebuilt"].setdefault(cid, []).append("cells")
        if make_thumbnail.stale(cid):
            make_thumbnail.render(cid)
            summary["rebuilt"].setdefault(cid, []).append("thumbnail")
    build_catalog.build()
    drift = tracked_drift()
    listed = any(any(v.values()) for v in summary["files"].values())
    summary["drift"] = drift
    # A change upstream, a rebuilt year, or a tree that differs from the
    # checkout (for example after a state upload that stopped part way) all
    # publish. Nothing else does.
    summary["changed"] = bool(summary["rebuilt"]) or listed or bool(drift)
    build_index.write_json(SUMMARY, summary)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"changed={'true' if summary['changed'] else 'false'}\n")
    print(json.dumps(summary), flush=True)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from-published", action="store_true")
    ap.add_argument("--force", action="store_true", help="rewrite every partition")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    run(args.from_published, args.force, args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
