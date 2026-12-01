"""The optional native collar adapter uses the independent world's same cows; no engine or database."""

import importlib.util
from pathlib import Path

import pytest


def test_native_collars_report_and_download_a_fence_on_the_independent_world():
    from opsim.native import find_lib

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("optional host-built firmware library is unavailable")
    path = Path(__file__).resolve().parents[1] / "sim/examples/native_collar.py"
    spec = importlib.util.spec_from_file_location("native_collar_example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run(1800)
    assert (
        result["elapsed_s"] == 1800 and result["collars"] == 6 and result["calves"] == 2
    )
    assert result["reporting"] == 6
    assert result["running_fence"] == [1] * 6
