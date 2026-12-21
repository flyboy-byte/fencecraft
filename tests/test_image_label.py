"""tools/image_label.py: a board image is named and described from what the build really contains, and a build folder
that doesn't match what was asked for is refused (the first-day images must be the right ones, Codex #181 F2)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import image_label  # noqa: E402


def build(tmp_path, uart=False, sf=9):
    b = tmp_path / "build"
    (b / "zephyr").mkdir(parents=True)
    (b / "zephyr" / ".config").write_text(
        f'CONFIG_BOARD="heltec_mesh_node_t096"\nCONFIG_FC_LORA_SF={sf}\nCONFIG_FC_LORA_BW_KHZ=500\n'
        "CONFIG_FC_LORA_FREQ_HZ=915000000\nCONFIG_FC_LORA_TX_DBM=6\n")
    overlay = "/x/firmware/base_l1/boards/agent_uart_heltec_mesh_node_t096.overlay" if uart else ""
    (b / "CMakeCache.txt").write_text(f"EXTRA_DTC_OVERLAY_FILE:UNINITIALIZED={overlay}\n")
    (b / "zephyr" / "zephyr.uf2").write_bytes(b"image")
    (tmp_path / "log").write_text("        FLASH:       95888 B       792 KB     11.82%\n")
    return b


def ask(tmp_path, **kw):
    return SimpleNamespace(**{"role": "base_l1", "board": "heltec_mesh_node_t096", "variant": "", "pulse": "n",
                              "uart": "n", "sf": 9, "bw": 500, "compiler": "true", "log": str(tmp_path / "log"),
                              "out": tmp_path / "images", **kw})


def test_a_usb_base_is_labelled_from_its_build(tmp_path):
    info = image_label.label(build(tmp_path), ask(tmp_path))
    assert info["role"] == "base" and info["base_link"] == "usb" and info["lora_sf"] == 9
    assert info["image"].startswith("fencecraft-base-heltec_mesh_node_t096-")
    saved = json.loads((tmp_path / "images" / info["image"].replace(".uf2", ".json")).read_text())
    assert saved["sha256"] == info["sha256"] and (tmp_path / "images" / info["image"]).read_bytes() == b"image"


@pytest.mark.parametrize("built, asked", [({"uart": True}, {}), ({}, {"uart": "y", "variant": "-uart"}),
                                          ({"sf": 8}, {})])
def test_a_build_that_differs_from_the_ask_is_refused(tmp_path, built, asked):
    with pytest.raises(SystemExit, match="doesn't match"):
        image_label.label(build(tmp_path, **built), ask(tmp_path, **asked))
    assert not (tmp_path / "images").exists()
