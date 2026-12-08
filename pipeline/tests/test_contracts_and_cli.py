"""Contract, security, mock-generation, and DAG planner tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from nisearth.cases import published_cases
from nisearth.cli import build_dag, cmd_plan, cmd_validate
from nisearth.paths import ROOT, WEB_DATA
from nisearth.schemas import (
    validate_index_list,
    validate_manifest_dict,
    validate_watch_dict,
    write_json_atomic,
)


def test_real_published_data_contracts() -> None:
    assert cmd_validate(WEB_DATA) == 0

    idx = json.loads((WEB_DATA / "index.json").read_text(encoding="utf-8"))
    ids = [item["id"] for item in idx]
    assert "langtang" not in ids
    assert set(ids) == set(published_cases())
    for item in idx:
        assert item["country_code"]
        assert "es" in item["country"] and "en" in item["country"]
        assert item["technique"] in ("backscatter", "insar")
        assert "NISAR" in item["sensors"]
        assert isinstance(item.get("keywords"), list) and item["keywords"]

    watch = json.loads((WEB_DATA / "live" / "watch.json").read_text(encoding="utf-8"))
    assert validate_watch_dict(watch) == []


def test_write_json_atomic_blocks_secret_leaks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FIRMS_MAP_KEY", "supersecret_firms_key_123")
    target = tmp_path / "public.json"
    target.write_text('{"safe": true}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="FIRMS_MAP_KEY"):
        write_json_atomic(target, {"url": "https://example.test/supersecret_firms_key_123/csv"})

    assert json.loads(target.read_text(encoding="utf-8")) == {"safe": True}
    assert not (tmp_path / "public.json.tmp").exists()


def test_make_mock_generates_valid_manifests_for_all_published_cases(tmp_path: Path) -> None:
    script = ROOT / "pipeline" / "make_mock.py"
    res = subprocess.run(
        [sys.executable, str(script), "--out-dir", str(tmp_path)],
        cwd=ROOT / "pipeline",
        capture_output=True,
        text=True,
        check=True,
    )
    assert "11 cases" in res.stdout
    idx = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert validate_index_list(idx, data_dir=tmp_path) == []
    for item in idx:
        m = json.loads((tmp_path / item["id"] / "manifest.json").read_text(encoding="utf-8"))
        assert validate_manifest_dict(m, case_dir=tmp_path / item["id"]) == []


def test_dag_plan_for_backscatter_and_insar_cases(capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_plan("niebla") == 0
    out_niebla = capsys.readouterr().out
    assert "search" in out_niebla and "risk" in out_niebla

    assert cmd_plan("lorca") == 0
    out_lorca = capsys.readouterr().out
    assert "insar_extract" in out_lorca and "lorca_risk" in out_lorca

    stages = [s.name for s in build_dag("venezuela")]
    assert stages == ["insar_extract", "insar_process", "insar_context", "world"]
