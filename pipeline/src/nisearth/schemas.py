"""JSON data contracts, validation rules, index enrichment, and atomic writers."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard

from nisearth.env import find_leaked_secrets

VALID_KINDS = ("flood", "fire", "earthquake", "landslide", "volcano", "subsidence")
VALID_REGIONS = ("es", "world")
VALID_DETREND = ("ramp", "offset", "x_dem")
VALID_INSAR_MODES = ("pairs", "chain")
VALID_TECHNIQUES = ("backscatter", "insar")


@dataclass(frozen=True)
class LocalizedName:
    es: str
    en: str


def _is_num(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_asset(case_dir: Path | None, rel: str | None, label: str, errors: list[str]) -> None:
    if case_dir is None or not rel:
        return
    target = case_dir / rel
    if not target.is_file() or target.stat().st_size == 0:
        errors.append(f"missing or empty asset for {label}: {target}")


def _validate_insar(ins: Any, errors: list[str]) -> None:
    if not isinstance(ins, dict):
        errors.append("insar must be an object")
        return
    if ins.get("mode") not in VALID_INSAR_MODES:
        errors.append(f"insar.mode invalid: {ins.get('mode')}")
    detrend = ins.get("detrend")
    if detrend is not None and detrend not in VALID_DETREND:
        errors.append(f"insar.detrend invalid: {detrend}")
    if not isinstance(ins.get("pairs"), list) or not ins["pairs"]:
        errors.append("insar.pairs must be a non-empty list")
    if not _is_num(ins.get("days")) or ins["days"] < 0:
        errors.append("insar.days must be a non-negative number")
    if not _is_num(ins.get("noise_cm")) or ins["noise_cm"] < 0:
        errors.append("insar.noise_cm must be a non-negative number")


def _validate_risk(risk: Any, case_dir: Path | None, check_assets: bool, errors: list[str]) -> None:
    if not isinstance(risk, dict):
        errors.append("risk must be an object")
        return
    scenario = risk.get("scenario")
    req = [
        "generated",
        "model",
        "cell_m",
        "cells",
        "classes",
        "pop_high",
        "pop_high_range",
        "components",
        "drivers",
        "hotspots",
        "stability",
        "sources",
        "files",
    ]
    if scenario != "snczi_t100_limited":
        req += ["pop_expected", "roads_high_km", "rail_high_km", "critical_high"]
    for key in req:
        if key not in risk:
            errors.append(f"risk missing key: {key}")
    classes = risk.get("classes")
    if not isinstance(classes, list) or len(classes) != 5:
        errors.append("risk.classes must have 5 entries")
    comps = risk.get("components")
    if isinstance(comps, dict):
        for factor in ("hazard", "exposure", "vulnerability"):
            val = comps.get(factor)
            if not _is_num(val) or not (0.0 <= float(val) <= 1.0):
                errors.append(f"risk.components.{factor} out of [0, 1]: {val}")
    if not _is_num(risk.get("pop_high")) or risk["pop_high"] < 0:
        errors.append(f"risk.pop_high invalid: {risk.get('pop_high')}")
    files = risk.get("files")
    if isinstance(files, dict) and check_assets:
        _check_asset(case_dir, files.get("geojson"), "risk.files.geojson", errors)
        _check_asset(case_dir, files.get("csv"), "risk.files.csv", errors)


def validate_manifest_dict(data: dict[str, Any], case_dir: Path | None = None) -> list[str]:
    """Validate a manifest dictionary (and referenced physical files if ``case_dir`` is given)."""
    errors: list[str] = []
    required = (
        "id",
        "title",
        "kind",
        "event",
        "mock",
        "bbox",
        "center",
        "coordinates",
        "pair",
        "frames",
        "layers",
        "series",
        "metrics",
        "overlays",
    )
    for key in required:
        if key not in data:
            errors.append(f"missing required key: {key}")
    if errors:
        return errors

    if data["kind"] not in VALID_KINDS:
        errors.append(f"invalid kind: {data['kind']}")
    region = data.get("region")
    if region is not None and region not in VALID_REGIONS:
        errors.append(f"invalid region: {region}")

    bbox = data["bbox"]
    if not (isinstance(bbox, list) and len(bbox) == 4 and all(_is_num(v) for v in bbox)):
        errors.append("bbox must be 4 finite numbers")
    elif bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
        errors.append(f"bbox min >= max: {bbox}")

    center = data["center"]
    if not (isinstance(center, list) and len(center) == 2 and all(_is_num(v) for v in center)):
        errors.append("center must be 2 finite numbers")
    elif (
        isinstance(bbox, list)
        and len(bbox) == 4
        and not (
            bbox[0] - 1e-6 <= center[0] <= bbox[2] + 1e-6 and bbox[1] - 1e-6 <= center[1] <= bbox[3] + 1e-6
        )
    ):
        errors.append(f"center {center} outside bbox {bbox}")

    coords = data["coordinates"]
    if not (
        isinstance(coords, list)
        and len(coords) == 4
        and all(isinstance(pt, list) and len(pt) == 2 and all(_is_num(v) for v in pt) for pt in coords)
    ):
        errors.append("coordinates must be 4 [lon, lat] pairs")

    check_assets = case_dir is not None and not bool(data.get("mock"))
    frames = data["frames"]
    if not isinstance(frames, list) or not frames:
        errors.append("frames must be a non-empty list")
    else:
        for i, fr in enumerate(frames):
            for k in ("date", "track", "hh", "hv"):
                if k not in fr:
                    errors.append(f"frames[{i}] missing {k}")
            if check_assets:
                for band in ("hh", "hv", "rgb"):
                    _check_asset(case_dir, fr.get(band), f"frames[{i}].{band}", errors)

    series = data["series"]
    if not isinstance(series, dict) or not all(k in series for k in ("dates", "hh", "hv")):
        errors.append("series must contain dates, hh, hv")
    elif not (len(series["dates"]) == len(series["hh"]) == len(series["hv"])):
        errors.append("series dates/hh/hv length mismatch")
    else:
        for k in ("hh", "hv"):
            if any(not _is_num(v) for v in series[k]):
                errors.append(f"series.{k} contains non-finite values")

    layers = data["layers"]
    if not isinstance(layers, dict):
        errors.append("layers must be an object")
    elif check_assets:
        for lk in ("mask", "change", "flood_t100"):
            _check_asset(case_dir, layers.get(lk), f"layers.{lk}", errors)

    overlays = data["overlays"]
    if not isinstance(overlays, dict):
        errors.append("overlays must be an object")
    elif check_assets:
        for ok_name, rel in overlays.items():
            _check_asset(case_dir, rel, f"overlays.{ok_name}", errors)

    if data.get("insar") is not None:
        _validate_insar(data["insar"], errors)
    if data.get("risk") is not None:
        _validate_risk(data["risk"], case_dir, check_assets, errors)

    s1 = data.get("s1")
    if isinstance(s1, dict) and check_assets:
        _check_asset(case_dir, s1.get("change"), "s1.change", errors)
        for i, fr in enumerate(s1.get("frames", [])):
            for band in ("hh", "hv", "rgb"):
                _check_asset(case_dir, fr.get(band), f"s1.frames[{i}].{band}", errors)

    official = data.get("official")
    if isinstance(official, dict) and check_assets:
        _check_asset(case_dir, official.get("file"), "official.file", errors)

    leaked = find_leaked_secrets(json.dumps(data, ensure_ascii=False))
    if leaked:
        errors.append(f"secret leak detected in manifest: {', '.join(leaked)}")
    return errors


def validate_index_list(items: list[dict[str, Any]], data_dir: Path | None = None) -> list[str]:
    """Validate index.json list items and verify linked case manifests when ``data_dir`` is provided."""
    errors: list[str] = []
    if not isinstance(items, list) or not items:
        return ["index must be a non-empty list"]
    seen: set[str] = set()
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"index[{i}] must be an object")
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid:
            errors.append(f"index[{i}] missing id")
            continue
        if cid in seen:
            errors.append(f"duplicate id in index: {cid}")
        seen.add(cid)
        if item.get("kind") not in VALID_KINDS:
            errors.append(f"index[{cid}] invalid kind: {item.get('kind')}")
        center = item.get("center")
        if not (isinstance(center, list) and len(center) == 2 and all(_is_num(v) for v in center)):
            errors.append(f"index[{cid}] invalid center: {center}")
        if "event" not in item or "title" not in item:
            errors.append(f"index[{cid}] missing title or event")
        if "technique" in item and item["technique"] not in VALID_TECHNIQUES:
            errors.append(f"index[{cid}] invalid technique: {item['technique']}")
        if data_dir is not None and not (data_dir / cid / "manifest.json").is_file():
            errors.append(f"index[{cid}] missing manifest at {data_dir / cid / 'manifest.json'}")
    return errors


def validate_watch_dict(data: dict[str, Any]) -> list[str]:
    """Validate live/watch.json structure and check for leaked credentials."""
    errors: list[str] = []
    for key in ("generated", "repeat_days", "hotspots", "industrial", "tracks_total", "fires", "tracks"):
        if key not in data:
            errors.append(f"watch missing key: {key}")
    if not isinstance(data.get("fires"), list):
        errors.append("watch.fires must be a list")
    if not isinstance(data.get("tracks"), list):
        errors.append("watch.tracks must be a list")
    leaked = find_leaked_secrets(json.dumps(data, ensure_ascii=False))
    if leaked:
        errors.append(f"secret leak detected in watch.json: {', '.join(leaked)}")
    return errors


def build_index_item(cid: str, case: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """Build a backwards-compatible, search-ready entry for ``index.json``."""
    center = [round(float(manifest["center"][0]), 4), round(float(manifest["center"][1]), 4)]
    item: dict[str, Any] = {
        "id": cid,
        "title": case["title"],
        "kind": case["kind"],
        "center": center,
        "event": case["event"],
        "region": case.get("region", "es"),
    }
    search = case.get("search")
    if isinstance(search, dict):
        if search.get("country_code"):
            item["country_code"] = search["country_code"]
        if search.get("country"):
            item["country"] = search["country"]
        if search.get("admin_area"):
            item["admin_area"] = search["admin_area"]
        if search.get("keywords"):
            item["keywords"] = list(search["keywords"])
    elif case.get("iso3"):
        item["country_code"] = case["iso3"]
    item["technique"] = "insar" if ("insar" in manifest or "insar" in case) else "backscatter"
    item["sensors"] = ["NISAR", "Sentinel-1"] if manifest.get("s1") else ["NISAR"]
    return item


def write_json_atomic(path: Path, data: Any, *, indent: int | None = 1) -> None:
    """Serialize JSON safely (blocking secret leaks) and replace ``path`` atomically."""
    if indent is None:
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    else:
        payload = json.dumps(data, ensure_ascii=False, indent=indent) + "\n"
    leaked = find_leaked_secrets(payload)
    if leaked:
        raise ValueError(f"Refusing to write {path}: secret(s) detected ({', '.join(leaked)})")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)
