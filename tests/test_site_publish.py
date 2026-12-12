"""Exercise the remote publish body with temporary files and no SSH or real sudo."""
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/deploy_site.sh"


@pytest.mark.parametrize("archive", ["valid", "corrupt", "incomplete"])
def test_site_is_unpacked_and_checked_before_live_files_are_replaced(tmp_path, archive):
    if not shutil.which("rsync"):
        pytest.skip("rsync required for the real publish operation")
    live = tmp_path / "live"
    live.mkdir()
    (live / "index.html").write_text("old home")
    (live / "obsolete.txt").write_text("old asset")
    upload = tmp_path / "upload"
    upload.mkdir()
    source = tmp_path / "source"
    source.mkdir()
    for name in ("index.html", "builders.html", "manual.html"):
        if archive != "incomplete" or name != "manual.html":
            (source / name).write_text("new " + name)
    if archive == "corrupt":
        (upload / "site.tgz").write_bytes(b"broken upload")
    else:
        with tarfile.open(upload / "site.tgz", "w:gz") as packed:
            for page in source.iterdir():
                packed.add(page, arcname=page.name)
    stubs = tmp_path / "bin"
    stubs.mkdir()
    sudo = stubs / "sudo"
    sudo.write_text('#!/bin/sh\nif [ "$1" = chown ]; then exit 0; fi\nexec "$@"\n')
    sudo.chmod(0o755)
    body = SCRIPT.read_text().split("<<'REMOTE'\n", 1)[1].split("\nREMOTE", 1)[0]
    body = body.replace("destination=/var/www/fencecraft.flyboybyte.com", f"destination={live}")
    body = body.replace("/var/www/.fencecraft-site.XXXXXXXX", str(tmp_path / ".stage.XXXXXXXX"))
    result = subprocess.run(["bash", "-s", "--", str(upload)], input=body, text=True, capture_output=True,
                            env={**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}"})
    assert not list(tmp_path.glob(".stage.*"))
    if archive == "valid":
        assert result.returncode == 0, result.stderr
        assert (live / "index.html").read_text() == "new index.html"
        assert (live / "manual.html").is_file()
        assert not (live / "obsolete.txt").exists()
    else:
        assert result.returncode != 0
        assert (live / "index.html").read_text() == "old home"
        assert (live / "obsolete.txt").read_text() == "old asset"
