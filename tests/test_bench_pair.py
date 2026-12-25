import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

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
    port.write.side_effect = len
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
    port.write.side_effect = len
    port.readline.return_value = b"error: identity readback failed"
    with pytest.raises(ValueError):
        provision(port, dict(role="collar", target="wio_tracker_l1", failed=0, state="ready"), args, lambda _: KEY)
    assert outcomes(args) == ["attempt", "unknown"]


READY = dict(role="collar", target="wio_tracker_l1", failed=0, state="ready")


def test_a_running_collar_refusing_is_not_success(tmp_path):
    """The firmware refuses `provision` unless blank and waiting at boot (Codex #181 F1): that is a failure, never a pair."""
    args = setup_pair(tmp_path)
    port = Mock(serial_number=None)
    port.write.side_effect = len
    port.readline.return_value = b"error: not waiting to be paired (already provisioned or still starting)"
    with pytest.raises(ValueError, match="refused"):
        provision(port, READY, args, lambda _: KEY)
    assert outcomes(args) == ["attempt", "refused"]


def test_no_reply_is_unknown_not_success(tmp_path, monkeypatch):
    clock = iter(range(0, 100, 2))
    monkeypatch.setattr("tools.bench_pair.time.monotonic", lambda: next(clock))
    args = setup_pair(tmp_path)
    port = Mock(serial_number=None)
    port.write.side_effect = len
    port.readline.return_value = b""
    with pytest.raises(ValueError, match="no confirmation"):
        provision(port, READY, args, lambda _: KEY)
    assert outcomes(args) == ["attempt", "unknown"]


@pytest.mark.parametrize("change, key", [(dict(collar=1), KEY), (dict(net=0), KEY), (dict(gps_done=False), KEY),
                                         ({}, "not-a-key"), ({}, KEY[:-2])])
def test_bad_input_writes_nothing(tmp_path, change, key):
    args = setup_pair(tmp_path)
    args.base = 1
    for k, v in change.items():
        setattr(args, k, v)
    port = Mock()
    with pytest.raises(ValueError):
        provision(port, READY, args, lambda _: key)
    port.write.assert_not_called()
    assert not args.record.exists()


def outcomes(args):
    return [json.loads(r)["outcome"] for r in args.record.read_text().splitlines()]


class BenchBoard:
    """Serial peer for the two firmware entry points. Lose the reply before or after flash."""

    def __init__(self, role, fault):
        self.role, self.fault = role, fault
        self.stored = False
        self.attempts = 0
        self.pending = []

    def reset_input_buffer(self):
        self.pending.clear()

    def write(self, data):
        assert data.endswith(b"\r")
        if data == b"identify\r":
            if self.role == "base":
                self.pending = [b"fencecraft base: not provisioned. provision <net hex> <base id> <ranch key 32 hex>\r\n",
                                b"fc1 base heltec_mesh_node_t096 ready 0\r\n"]
            else:
                self.pending = [data, b"fc1 collar wio_tracker_l1 ready 0\n"]
            return len(data)
        self.attempts += 1
        assert self.attempts == 1
        if self.role == "base":
            assert data == b"provision 4f50 1 " + KEY.encode() + b"\r"
            bad = b"error: provision <net hex> <base id> <ranch key 32 hex>"
            ok = b"ok: restarting as a base radio (binary from now on)"
        else:
            assert data == b"provision 305419896 4f50 1 298fdc7da62c81ab4e54c67d6bffe73e\r"
            self.pending.append(data)
            bad = b"error: provision <collar id> <net hex> <base id> <32 hex key>"
            ok = b"ok 305419896: restarting"
        if self.fault == "short":
            return len(data) // 2
        if self.fault == "format":
            self.pending.append(bad)
        elif self.fault == "unexpected":
            self.pending.append(b"error: " + data)
        else:
            self.stored = True
            if self.fault != "disconnect":
                self.pending.append(b"error: identity readback failed" if self.fault == "flash" else ok)
        return len(data)

    def readline(self, limit):
        if not self.pending:
            raise OSError("USB unplugged")
        return self.pending.pop(0)[:limit]


@pytest.mark.parametrize("role", ["base", "collar"])
@pytest.mark.parametrize("fault, expected", [(None, "flash_readback_ok"), ("short", "unknown"),
                                             ("disconnect", "unknown"), ("flash", "unknown"),
                                             ("unexpected", "unknown"), ("format", "refused")])
def test_pairing_conversation(tmp_path, role, fault, expected):
    args = setup_pair(tmp_path)
    if role == "base":
        args.role, args.collar = role, 0
    board = BenchBoard(role, fault)
    info = inspect_board(board)
    if fault:
        with pytest.raises(ValueError, match="refused" if expected == "refused" else "Identity unknown") as err:
            provision(board, info, args, lambda _: KEY)
        message = str(err.value)
    else:
        provision(board, info, args, lambda _: KEY)
        message = ""
    assert board.attempts == 1
    assert board.stored == (fault in (None, "disconnect", "flash"))
    assert outcomes(args) == ["attempt", expected]
    for secret in (KEY, "298fdc7da62c81ab4e54c67d6bffe73e"):
        assert secret not in message + args.record.read_text()


def test_a_lost_first_reply_is_asked_again():
    """The T096's first line after plugging in went unanswered (2026-12-25); only `identify`, which writes nothing, is repeated."""
    port = Mock()
    port.write.side_effect = len
    port.readline.side_effect = lambda _: b"fc1 base heltec_mesh_node_t096 ready 0" if port.write.call_count > 1 else b""
    with patch("tools.bench_pair.time.monotonic", side_effect=range(100)):
        assert inspect_board(port)["failed"] == 0
    assert [c.args[0] for c in port.write.call_args_list] == [b"identify\r"] * 2
