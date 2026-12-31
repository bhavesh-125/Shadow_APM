"""Opt-in validation only. Run by explicit path with the isolated fixtures.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import Counter
import json
from pathlib import Path
import subprocess

import httpx
import pytest

from backend.tests import shield_evaluation as original
from backend.tests import shield_measurement as revised
from backend.tests.shield_gate import percentile
from backend.tests.test_observation_worker import registry
from backend.tests.test_proxy_live import DEMO, ORIGIN


def record(recorder, values, split):
    for value in values:
        i = recorder.count
        recorder.starts[i] = 0
        recorder.wakes[i] = (value + 5) / 1000
        recorder.memory[i] = 1000 if i == 0 else i
        recorder.count += 1
    recorder.finish(recorder.count - len(values) + split, 0.5, 1)


def test_combined_uses_all_wakes():
    recorder = revised.Recorder()
    record(recorder, [999], 1)
    for _ in range(5):
        record(recorder, [0] * 18 + [7, 9], 18)
    phases, peak = recorder.aggregate(True)
    assert peak == 100 and phases["warm"]["n"] == 1
    assert phases["forward"]["n"] == 90 and phases["forward"]["p95"] == 0
    assert phases["drain"]["n"] == 10
    assert phases["combined"] == dict(n=100, ms=5000, median=0, p95=7, p99=9, maximum=9)
    off = dict(n=100, median=10, p95=20, lag95=0, cpu=0, peak=0, settled=[0] * 5,
               writer={}, project95=0, sanitize95=0, growth=0)
    assert original.breaches(off, dict(off, lag95=phases["combined"]["p95"])) == ["lag"]


@pytest.mark.parametrize("split", [0, 1, 3])
def test_phase_edges_without_warmup(split):
    recorder = revised.Recorder()
    record(recorder, [1, 3, 2], split)
    phases, peak = recorder.aggregate(False)
    assert phases["warm"] is None and peak == 1000
    assert phases["forward"]["n"] == split and phases["drain"]["n"] == 3 - split
    assert phases["combined"]["p95"] == percentile([1, 3, 2])
    for name in ("forward", "drain"):
        if not phases[name]["n"]:
            assert "p95" not in phases[name]


def test_incomplete_probe_is_invalid():
    with pytest.raises(OverflowError):
        asyncio.run(revised.Recorder(0).probe())
    with pytest.raises(ValueError):
        revised.Recorder().aggregate(False)
    with pytest.raises(ValueError):
        revised.Recorder().finish(1, 0, 0)


def test_unchanged_thresholds():
    base = dict(n=1000, median=10, p95=20, lag95=1, cpu=20, peak=90, settled=[0] * 5,
                writer={}, project95=0, sanitize95=0, growth=0)
    edge = dict(base, lag95=3, median=11, p95=23, cpu=35, peak=122, project95=2,
                sanitize95=2, growth=5, writer={"dropped_full": 10})
    assert set(original.breaches(base, edge)) == {"lag", "median", "p95", "cpu", "peak"}
    over = dict(base, project95=2.001, sanitize95=2.001, growth=5.001, writer={"dropped_full": 11})
    assert set(original.breaches(base, over)) == {"projection", "sanitizer", "retained", "loss"}


def test_paired_harness(registry, writer_engine, monkeypatch):
    async def run():
        demo = Path(DEMO)
        plan = json.loads(subprocess.check_output([
            demo / ".venv/Scripts/python.exe", "-B", "-c",
            "import json; from scripts.traffic import build_plan; "
            "print(json.dumps(build_plan(17,56,read_only=True)))",
        ], cwd=demo))
        assert len(plan) == 56 and all(m == "GET" for m, _ in plan)
        paths = [path for _, path in plan]
        reference = {}
        async with httpx.AsyncClient(trust_env=False) as client:
            for path in sorted(set(paths)):
                response = await client.get(ORIGIN + path)
                assert response.status_code == 200
                reference[path] = response.content, response.headers["content-type"]

        comparisons = [("old_off", "new_off"), ("old_delayed", "new_delayed"),
                       ("old_off", "old_delayed"), ("new_off", "new_delayed")]
        totals = {right + "-" + left: Counter() for left, right in comparisons}
        for trial in range(1, 6):
            rows = {}
            for enabled in ([False, True] if trial % 2 else [True, False]):
                mode = "delayed" if enabled else "off"
                for variant in (["old", "new"] if (trial + enabled) % 2 else ["new", "old"]):
                    arm = original.arm if variant == "old" else revised.arm
                    with monkeypatch.context() as patch:
                        row = await arm(patch, registry, writer_engine, mode, enabled, paths, reference)
                    assert row["n"] == row["sends"] == 48
                    assert row["writer"]["persisted"] == 48
                    if enabled:
                        assert row["shield"]["attempted"] == row["shield"]["success"] == 48
                    else:
                        assert not row["shield"]
                    if variant == "new":
                        p = row["phases"]
                        assert p["forward"]["n"] + p["drain"]["n"] == p["combined"]["n"]
                        assert row["lag95"] == p["combined"]["p95"]
                    name = variant + "_" + mode
                    rows[name] = row
                    original.emit("MEASURE", trial=trial, name=name, **row)
            for left, right in comparisons:
                key = right + "-" + left
                hits = original.breaches(rows[left], rows[right])
                totals[key].update(hits)
                original.emit("COMPARE", trial=trial, pair=key, hits=hits)
        original.emit("REVIEW", recurring={key: [k for k, n in counts.items() if n >= 3]
                                          for key, counts in totals.items()})

    asyncio.run(run())
