import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.bench_pair import inspect_board, provision

KEY = "000102030405060708090a0b0c0d0e0f"


def setup_pair(tmp_path):
    return SimpleNamespace(role="collar", base=1, collar=0x12345678, net=0x4f50,
                           gps_done=True, record=tmp_path / "unit.jsonl")


@pytest.mark.parametrize("base", [False, True])
def test_pair(tmp_path, base):
    args = setup_pair(tmp_path)
    port = Mock(serial_number="A")
    if base:
        args.role, args.collar = "base", 0
        port.readline.side_effect = [b"fc1 base heltec_mesh_node_t096 ready 8", b"ok: restarting as a base radio (binary from now on)"]
        expected = "provision 4f50 1 " + KEY
    else:
        port.readline.side_effect = [b"identify", b"fc1 collar wio_tracker_l1 ready 0", b"ok 305419896: restarting"]
        expected = "provision 305419896 4f50 1 298fdc7da62c81ab4e54c67d6bffe73e"
    info = inspect_board(port)
    provision(port, info, args, lambda _: KEY)
    port.write.assert_called_with(expected.encode() + b"\r")
    log = args.record.read_text()
    assert KEY not in log and expected.split()[-1] not in log
    assert [json.loads(row)["outcome"] for row in log.splitlines()] == ["attempt", "flash_readback_ok"]
    with pytest.raises(FileExistsError):
        provision(port, info, args, lambda _: KEY)
    assert port.write.call_count == 2


@pytest.mark.parametrize("change", [dict(role="base"), dict(target="unknown"), dict(failed=128), dict(state="busy"), {}])
def test_refuse_before_key(tmp_path, change):
    args = setup_pair(tmp_path)
    args.gps_done = bool(change)
    port, prompt = Mock(), Mock()
    info = dict(role="collar", target="wio_tracker_l1", failed=0, state="ready")
    with pytest.raises(ValueError):
        provision(port, info | change, args, prompt)
    prompt.assert_not_called()
    port.write.assert_not_called()


def test_failed_readback_is_not_success(tmp_path):
    args = setup_pair(tmp_path)
    port = Mock(serial_number=None)
    port.readline.return_value = b"error: identity readback failed"
    with pytest.raises(ValueError):
        provision(port, dict(role="collar", target="wio_tracker_l1", failed=0, state="ready"), args, lambda _: KEY)
    assert json.loads(args.record.read_text())["outcome"] == "attempt"
