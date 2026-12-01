"""Run the app's plain JavaScript tests (tests/web/*.test.mjs) with node, if node is installed."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_web_js():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    web = Path(__file__).parent / "web"
    r = subprocess.run([node, "--test", *sorted(str(p) for p in web.glob("*.test.mjs"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
