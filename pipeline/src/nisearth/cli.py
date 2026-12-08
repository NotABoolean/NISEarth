"""Unified declarative CLI and file-dependency DAG runner for NISEarth."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nisearth.cases import CASES, published_cases
from nisearth.paths import ROOT, WEB_DATA, WORK
from nisearth.schemas import (
    build_index_item,
    validate_index_list,
    validate_manifest_dict,
    validate_watch_dict,
    write_json_atomic,
)


@dataclass(frozen=True)
class Stage:
    name: str
    script: str
    args: tuple[str, ...]
    inputs: tuple[Path, ...]
    outputs: tuple[Path, ...]
    manifest_key: str | None = None


def _manifest_has_key(cid: str, key: str) -> bool:
    mpath = WEB_DATA / cid / "manifest.json"
    if not mpath.is_file():
        return False
    data = json.loads(mpath.read_text(encoding="utf-8"))
    return bool(data.get(key))


def build_dag(cid: str, *, workers: int = 4) -> list[Stage]:
    """Build the ordered dependency graph of pipeline stages for case ``cid``."""
    case = CASES[cid]
    work = WORK / cid
    out = WEB_DATA / cid
    manifest = out / "manifest.json"
    stages: list[Stage] = []

    if "insar" in case:
        pairs_json = work / "gunw_pairs.json"
        insar_tif = work / "insar_final.tif"
        stages.append(
            Stage(
                "insar_extract", "08_insar.py", ("extract", cid, "--workers", str(workers)), (), (pairs_json,)
            )
        )
        stages.append(
            Stage("insar_process", "08_insar.py", ("process", cid), (pairs_json,), (insar_tif, manifest))
        )
        ctx = case["insar"].get("context", {})
        ctx_outs: list[Path] = []
        if case["kind"] == "earthquake":
            ctx_outs.append(out / "events.geojson")
        if ctx.get("osm_relation"):
            ctx_outs.append(out / "ref.geojson")
        if ctx.get("rail"):
            ctx_outs.append(out / "rail.geojson")
        if ctx_outs or (work / "s1").exists():
            stages.append(
                Stage(
                    "insar_context",
                    "08_insar.py",
                    ("context", cid),
                    (insar_tif,),
                    tuple(ctx_outs) or (manifest,),
                )
            )
        if cid == "cdmx":
            stages.append(
                Stage(
                    "risk",
                    "07_risk.py",
                    (cid,),
                    (insar_tif, manifest),
                    (out / "risk.geojson", out / "risk.csv"),
                )
            )
        if cid == "lorca":
            stages.append(Stage("lorca_rain", "09_lorca_rain.py", (), (manifest,), (out / "rain-era5.json",)))
            stages.append(
                Stage("lorca_flood", "10_lorca_flood.py", (), (manifest,), (out / "flood-t100.png",))
            )
            stages.append(
                Stage(
                    "lorca_risk",
                    "11_lorca_risk.py",
                    (),
                    (out / "flood-t100.png",),
                    (out / "risk.geojson", out / "risk.csv"),
                )
            )
    else:
        granules = WORK / f"{cid}_granules.json"
        pair_after = work / f"{case['pair'][1].replace('-', '')}_p{case['track']}.tif"
        mask_tif = work / "mask.tif"
        stages.append(Stage("search", "01_search.py", (cid,), (), (granules,)))
        stages.append(
            Stage(
                "extract",
                "02_extract.py",
                (cid, "--track", str(case["track"]), "--workers", str(workers)),
                (granules,),
                (pair_after,),
            )
        )
        stages.append(Stage("process", "03_process.py", (cid,), (pair_after,), (mask_tif, manifest)))
        if cid in ("niebla", "dana", "mozambique", "rasuwa"):
            stages.append(
                Stage("context", "04_context.py", (cid,), (mask_tif,), (out / "roads_affected.geojson",))
            )
        if cid in ("niebla", "dana", "rasuwa"):
            stages.append(
                Stage(
                    "exposure",
                    "06_exposure.py",
                    (cid,),
                    (mask_tif, manifest),
                    (manifest,),
                    manifest_key="exposure",
                )
            )
            ext_out = (out / "firms.geojson",) if case["kind"] == "fire" else (manifest,)
            stages.append(
                Stage(
                    "external", "05_external.py", (cid,), (mask_tif, manifest), ext_out, manifest_key="daily"
                )
            )
        if case["kind"] in ("fire", "flood", "landslide", "subsidence"):
            stages.append(
                Stage(
                    "risk",
                    "07_risk.py",
                    (cid,),
                    (mask_tif, manifest),
                    (out / "risk.geojson", out / "risk.csv"),
                )
            )

    if case.get("region") == "world" and case.get("official"):
        stages.append(Stage("world", "09_world.py", (cid,), (manifest,), (out / "official.webp",)))
    return stages


def stage_needs_run(stage: Stage, cid: str, *, force: bool = False) -> tuple[bool, str]:
    """Determine if a stage must run based on missing outputs, manifest keys, or input mtimes."""
    if force:
        return True, "forced"
    if stage.manifest_key and not _manifest_has_key(cid, stage.manifest_key):
        return True, f"manifest missing '{stage.manifest_key}'"
    missing = [p.name for p in stage.outputs if not p.is_file()]
    if missing:
        return True, f"missing {', '.join(missing)}"
    if stage.inputs and stage.outputs:
        existing_in = [p for p in stage.inputs if p.is_file()]
        if existing_in:
            newest_in = max(p.stat().st_mtime for p in existing_in)
            oldest_out = min(p.stat().st_mtime for p in stage.outputs)
            if newest_in > oldest_out + 1e-6 and all(p not in stage.outputs for p in stage.inputs):
                return True, "inputs newer than outputs"
    return False, "up-to-date"


def cmd_validate(data_dir: Path) -> int:
    """Validate index.json, all published case manifests + assets, and watch.json."""
    total_errors = 0
    idx_path = data_dir / "index.json"
    if not idx_path.is_file():
        print(f"[FAIL] missing {idx_path}")
        return 1
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    idx_errs = validate_index_list(idx, data_dir=data_dir)
    if idx_errs:
        print(f"[FAIL] index.json ({len(idx_errs)} errors):")
        for e in idx_errs:
            print(f"  - {e}")
        total_errors += len(idx_errs)
    else:
        print(f"[OK] index.json ({len(idx)} cases)")

    pub = published_cases()
    for cid in sorted(pub):
        case_dir = data_dir / cid
        mpath = case_dir / "manifest.json"
        if not mpath.is_file():
            print(f"[FAIL] {cid}: missing {mpath}")
            total_errors += 1
            continue
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        errs = validate_manifest_dict(manifest, case_dir=case_dir)
        if errs:
            print(f"[FAIL] {cid} ({len(errs)} errors):")
            for e in errs:
                print(f"  - {e}")
            total_errors += len(errs)
        else:
            print(f"[OK] {cid}: manifest + assets valid ({len(manifest['frames'])} frames)")

    watch_path = data_dir / "live" / "watch.json"
    if watch_path.is_file():
        watch = json.loads(watch_path.read_text(encoding="utf-8"))
        w_errs = validate_watch_dict(watch)
        if w_errs:
            print(f"[FAIL] live/watch.json ({len(w_errs)} errors):")
            for e in w_errs:
                print(f"  - {e}")
            total_errors += len(w_errs)
        else:
            print(f"[OK] live/watch.json ({len(watch['fires'])} active fires)")
    return 1 if total_errors else 0


def cmd_rebuild_index(data_dir: Path) -> int:
    """Rebuild ``index.json`` deterministically from published cases and manifests."""
    items: list[dict[str, Any]] = []
    for cid, case in published_cases().items():
        mpath = data_dir / cid / "manifest.json"
        if not mpath.is_file():
            continue
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        items.append(build_index_item(cid, case, manifest))
    errs = validate_index_list(items, data_dir=data_dir)
    if errs:
        for e in errs:
            print(f"[FAIL] {e}")
        return 1
    write_json_atomic(data_dir / "index.json", items, indent=1)
    print(f"[OK] rebuilt {data_dir / 'index.json'} ({len(items)} published cases)")
    return 0


def cmd_plan(cid: str, *, force: bool = False, workers: int = 4) -> int:
    """Print the dependency DAG execution plan for case ``cid`` without running commands."""
    stages = build_dag(cid, workers=workers)
    print(f"== Plan for {cid} ({len(stages)} stages) ==")
    for st in stages:
        run, reason = stage_needs_run(st, cid, force=force)
        tag = "RUN " if run else "SKIP"
        print(f"  [{tag}] {st.name:<15} ({reason}) -> {st.script} {' '.join(st.args)}")
    return 0


def cmd_build(cid: str, *, force: bool = False, workers: int = 4) -> int:
    """Execute outdated DAG stages for case ``cid`` in dependency order."""
    stages = build_dag(cid, workers=workers)
    pipeline_dir = ROOT / "pipeline"
    for st in stages:
        run, reason = stage_needs_run(st, cid, force=force)
        if not run:
            print(f"[skip] {st.name} ({reason})")
            continue
        cmd = [sys.executable, str(pipeline_dir / st.script), *st.args]
        print(f"[run] {st.name} ({reason}): {' '.join(cmd)}", flush=True)
        subprocess.run(cmd, cwd=pipeline_dir, check=True)
    return cmd_rebuild_index(WEB_DATA)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="nisearth", description="NISEarth SAR/InSAR pipeline CLI")
    sub = ap.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate index.json, manifests, and physical assets")
    p_val.add_argument("--data-dir", type=Path, default=WEB_DATA)

    p_idx = sub.add_parser("rebuild-index", help="Rebuild web/public/data/index.json with search metadata")
    p_idx.add_argument("--data-dir", type=Path, default=WEB_DATA)

    p_plan = sub.add_parser("plan", help="Show dependency DAG status for a case")
    p_plan.add_argument("case", choices=sorted(CASES))
    p_plan.add_argument("--force", action="store_true")
    p_plan.add_argument("--workers", type=int, default=4)

    p_build = sub.add_parser("build", help="Run outdated DAG stages for a case")
    p_build.add_argument("case", choices=sorted(CASES))
    p_build.add_argument("--force", action="store_true")
    p_build.add_argument("--workers", type=int, default=4)

    args = ap.parse_args(argv)
    if args.command == "validate":
        return cmd_validate(args.data_dir)
    if args.command == "rebuild-index":
        return cmd_rebuild_index(args.data_dir)
    if args.command == "plan":
        return cmd_plan(args.case, force=args.force, workers=args.workers)
    if args.command == "build":
        return cmd_build(args.case, force=args.force, workers=args.workers)
    return 1
