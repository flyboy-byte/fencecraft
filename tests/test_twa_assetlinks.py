import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "twa-assetlinks.py"


def test_asset_links_cli_accepts_only_real_package_and_fingerprint_forms():
    fingerprint = ":".join(["ab"] * 32)
    result = subprocess.run([sys.executable, str(SCRIPT), "com.example.fencecraft", fingerprint,
                             fingerprint.upper()], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {"namespace": "android_app", "package_name": "com.example.fencecraft",
                   "sha256_cert_fingerprints": [fingerprint.upper()]},
    }]

    for package, digest in (("single_name", fingerprint), ("com.example.app", "ab:cd")):
        failed = subprocess.run([sys.executable, str(SCRIPT), package, digest], capture_output=True, text=True)
        assert failed.returncode == 2 and not failed.stdout
