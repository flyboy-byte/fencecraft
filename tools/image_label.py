"""Label a finished board build (called by tools/build_collar.sh): check the build has the settings that were asked for,
then copy the image to runs/images/ under a name that says what it is, with a .json beside it.

The settings are read back from the build itself (its .config and CMake cache), not taken from the command line, so a
stale build folder can't pass for the image that was wanted."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE = {"collar": "collar", "base_l1": "base"}


def config(build: Path) -> dict:
    out = {}
    for line in (build / "zephyr" / ".config").read_text().splitlines():
        m = re.fullmatch(r"(CONFIG_\w+)=(.*)", line)
        if m:
            out[m[1]] = m[2].strip('"')
    return out


def cached(build: Path, key: str) -> str:
    m = re.search(rf"^{key}:[A-Z]*=(.*)$", (build / "CMakeCache.txt").read_text(), re.M)
    return m[1] if m else ""


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def zephyr_version() -> str | None:
    try:
        return git("-C", str(ROOT / "runs/zephyr/zephyr"), "describe", "--tags", "--always")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def label(build: Path, a) -> dict:
    cfg = config(build)
    overlay = cached(build, "EXTRA_DTC_OVERLAY_FILE")
    got = {"board": cfg.get("CONFIG_BOARD"), "sf": int(cfg.get("CONFIG_FC_LORA_SF", 0)),
           "bw_khz": int(cfg.get("CONFIG_FC_LORA_BW_KHZ", 0)),
           "pulse_board": cfg.get("CONFIG_FC_PULSE_BOARD") == "y", "uart_overlay": "agent_uart" in overlay}
    want = {"board": a.board, "sf": a.sf, "bw_khz": a.bw, "pulse_board": a.pulse == "y", "uart_overlay": a.uart == "y"}
    wrong = [f"{k}: asked {want[k]}, built {got[k]}" for k in want if want[k] != got[k]]
    if wrong:
        sys.exit(f"{a.role}: this build doesn't match what was asked ({'; '.join(wrong)}). Delete {build} and build again.")
    uf2 = build / "zephyr" / "zephyr.uf2"
    digest = hashlib.sha256(uf2.read_bytes()).hexdigest()
    commit = git("rev-parse", "--short=12", "HEAD")
    dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    use = dict(re.findall(r"^\s*(FLASH|RAM):\s+(\d+ [KMG]?B\s+\d+ [KMG]?B\s+[\d.]+%)", Path(a.log).read_text(), re.M))
    compiler = subprocess.run([a.compiler, "--version"], capture_output=True, text=True).stdout.splitlines()[:1]
    role = ROLE[a.role]
    name = f"fencecraft-{role}-{a.board}{a.variant}-{commit}{'-dirty' if dirty else ''}"
    info = {"image": name + ".uf2", "sha256": digest, "commit": commit, "uncommitted_changes": dirty,
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "role": role, "board": a.board,
            "base_link": ("uart" if got["uart_overlay"] else "usb") if role == "base" else None,
            "lora_hz": int(cfg.get("CONFIG_FC_LORA_FREQ_HZ", 0)), "lora_sf": got["sf"], "lora_bw_khz": got["bw_khz"],
            "lora_dbm": int(cfg.get("CONFIG_FC_LORA_TX_DBM", 0)), "pulse_board": got["pulse_board"],
            "flash": use.get("FLASH"), "ram": use.get("RAM"), "compiler": compiler[0] if compiler else None,
            "zephyr": zephyr_version()}
    out = a.out or ROOT / "runs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(uf2, out / info["image"])
    (out / (name + ".json")).write_text(json.dumps(info, indent=1) + "\n")
    print(f"{role} image: {out / info['image']} sha256 {digest[:16]}"
          f"{' (uncommitted changes: rebuild from a clean checkout for a board)' if dirty else ''}")
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("build", type=Path)
    for k in ("role", "board", "variant", "pulse", "uart", "compiler", "log"):
        ap.add_argument(f"--{k}", required=k != "variant", default="")
    ap.add_argument("--sf", type=int, required=True)
    ap.add_argument("--bw", type=int, required=True)
    ap.add_argument("--out", type=Path, help="where labelled images go (default runs/images)")
    a = ap.parse_args()
    label(a.build, a)


if __name__ == "__main__":
    main()
