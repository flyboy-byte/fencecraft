"""The walk page runs the collar firmware as WebAssembly (firmware/web, app/web/walk). Two checks: the committed build is
today's firmware (a stale one would ship old cue logic to phones), and a made-up walk through it warns and then pulses."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WASM = ROOT / "app/web/walk/collar.wasm"


@pytest.mark.skipif(not (shutil.which("clang++") and shutil.which("wasm-ld")), reason="no clang/wasm-ld to rebuild with")
def test_committed_collar_wasm_is_todays_firmware(tmp_path):
    fresh = tmp_path / "collar.wasm"
    subprocess.run([str(ROOT / "firmware/web/build.sh"), str(fresh)], check=True, capture_output=True)
    assert fresh.read_bytes() == WASM.read_bytes(), "firmware changed: run firmware/web/build.sh and commit collar.wasm"


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_a_walk_out_through_the_fence_warns_then_pulses():
    out = subprocess.run(["node", str(ROOT / "tools/walk_replay.mjs"), "--synthetic", "--json"],
                         check=True, capture_output=True, text=True).stdout
    s = json.loads(out)
    assert s["warnings"] >= 1
    assert 1 <= s["pulses"] <= 4  # 2 in the zones, at most 2 guiding her home (limits.hpp)
    assert all(e <= 1.0 for e in s["pulseEnergiesJ"])  # ENERGY_CEILING_MJ_CATTLE (limits.hpp)


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_walk_evidence_uses_the_operator_label_for_stationary_tests():
    script = """
      import assert from 'node:assert/strict';
      import { evidence } from './app/web/walk/collar.js';

      const degreesPerMetre = 180 / (Math.PI * 6371008.8);
      const fixes = Array.from({ length: 31 }, (_, i) => ({
        lat: 0, lon: i * degreesPerMetre, t: i * 1000, accuracy: 3,
      }));
      const oldWalk = evidence({ fixes });
      assert.equal(oldWalk.cep95M, 15);
      assert.equal(oldWalk.standing, false);
      assert.equal(evidence({ fixes, stationaryTest: false }).standing, false);

      const stationaryFixes = fixes.map((fix) => ({ ...fix, lon: 0 }));
      const standingTest = evidence({ fixes: stationaryFixes, stationaryTest: true });
      assert.equal(standingTest.standing, true);
      assert.equal(standingTest.cep95M, 0);
    """
    subprocess.run(["node", "--input-type=module", "-e", script], check=True, cwd=ROOT)
