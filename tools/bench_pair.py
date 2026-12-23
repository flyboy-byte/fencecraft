"""Inspect or provision a fresh USB radio. See tools/bench-pair.md."""
import argparse
import getpass
import json
import re
import sys
import time
from datetime import datetime, timezone

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def exchange(port, command, pattern):
    port.write(command + b"\r")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        line = port.readline(256).strip()
        if line.startswith(b"error:"):
            raise ValueError("board refused command, inspect manually")
        if re.fullmatch(pattern, line):
            return line.decode("ascii")
    raise ValueError("no confirmation, inspect board before retrying")


def inspect_board(port):
    port.reset_input_buffer()
    reply = exchange(port, b"identify", rb"fc1 (collar|base) [a-z0-9_]+ (ready|busy) [0-9a-f]+")
    _, role, target, state, failed = reply.split()
    return dict(role=role, target=target, state=state, failed=int(failed, 16))


def provision(port, info, args, prompt):
    collar = args.role == "collar"
    targets = ("wio_tracker_l1",) if collar else ("wio_tracker_l1", "heltec_mesh_node_t096")  # either makes a base radio
    if (info["role"], info["state"]) != (args.role, "ready") or info["target"] not in targets:
        raise ValueError("unexpected firmware or device already in use")
    if info["failed"] & (0x87 if collar else 0x81):
        raise ValueError("radio, flash or required GPS checks failed")
    if not 0 < args.net <= 65535 or not 0 < args.base < 0xffffffff:
        raise ValueError("invalid network or base")
    if collar and (not args.gps_done or not 0 < args.collar < 0xffffffff or args.collar == args.base):
        raise ValueError("finish GPS measurements and specify a distinct collar ID")
    if not collar and args.collar:
        raise ValueError("omit collar ID when pairing base")
    secret = prompt("Ranch key (32 hex digits): ")
    if not re.fullmatch("[0-9a-fA-F]{32}", secret):
        raise ValueError("invalid key format")
    key = bytes.fromhex(secret)
    prefix = f"provision {args.net:x} {args.base} "
    ack = rb"ok: restarting as a base radio \(binary from now on\)"
    if collar:
        # Match firmware/common/src/crypto.cpp derive_collar_key, one little-endian block.
        aes = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
        key = aes.update(args.collar.to_bytes(16, "little")) + aes.finalize()
        prefix = f"provision {args.collar} {args.net:x} {args.base} "
        ack = f"ok {args.collar}: restarting".encode()
    with open(args.record, "x", encoding="utf8") as log:
        def record(state):
            log.write(json.dumps(dict(**info, net=args.net, base=args.base, collar=args.collar,
                                      usb_serial=getattr(port, "serial_number", None),
                                      utc=datetime.now(timezone.utc).isoformat(), outcome=state)) + "\n")
            log.flush()
        record("attempt")
        exchange(port, prefix.encode() + key.hex().encode(), ack)
        record("flash_readback_ok")


def main():
    import serial
    from serial.tools.list_ports import comports
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("port")
    p.add_argument("--role", choices=["base", "collar"], help="write identity (default is inspection only)")
    p.add_argument("--net", type=lambda x: int(x, 16), default=0x4f50)
    p.add_argument("--base", type=int, default=1)
    p.add_argument("--collar", type=int, default=0)
    p.add_argument("--gps-done", action="store_true")
    p.add_argument("--record")
    args = p.parse_args()
    if args.role and (not args.record or not sys.stdin.isatty()):
        p.error("provisioning needs a private terminal and new --record file")
    with serial.Serial(args.port, 115200, timeout=.25, write_timeout=2, exclusive=True) as port:
        port.serial_number = next((d.serial_number for d in comports() if d.device == args.port), None)
        info = inspect_board(port)
        print(json.dumps(info))
        if args.role:
            provision(port, info, args, getpass.getpass)
            print("Flash readback confirmed. Check reboot and radio traffic separately.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
