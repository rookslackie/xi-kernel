#!/usr/bin/env python3
"""Actual QEMU serial boot smoke test, run where qemu-system-i386 is installed."""

import argparse
import os
import select
import subprocess
import time


def read_until(proc, token, timeout=15):
    end = time.monotonic() + timeout
    output = b""
    while token not in output and time.monotonic() < end:
        readable, _, _ = select.select([proc.stdout], [], [], max(0, end - time.monotonic()))
        if readable:
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                break
            output += chunk
        if proc.poll() is not None and not readable:
            break
    if token not in output:
        raise AssertionError(f"QEMU did not emit {token!r}; received {output[-1024:]!r}")
    return output


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--qemu", required=True)
    args.add_argument("--kernel", required=True)
    opts = args.parse_args()
    proc = subprocess.Popen([
        opts.qemu, "-accel", "tcg", "-m", "32M", "-kernel", opts.kernel,
        "-display", "none", "-monitor", "none", "-serial", "stdio", "-net", "none",
        "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04",
    ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        read_until(proc, b"XiOS bootlab 0.1 ready\r\nxi> ")
        proc.stdin.write(b"status\r")
        proc.stdin.flush()
        read_until(proc, b"memory volatile; no filesystem\r\nxi> ")
        proc.stdin.write(b"echo still with\r")
        proc.stdin.flush()
        read_until(proc, b"still with\r\nxi> ")
        proc.stdin.write(b"poweroff\r")
        proc.stdin.flush()
        read_until(proc, b"XiOS poweroff requested\r\n")
        proc.wait(timeout=5)
        if proc.returncode != 1:  # isa-debug-exit exits with (value << 1) | 1
            raise AssertionError(f"QEMU exit code {proc.returncode}; expected 1")
        print("QEMU boot, serial shell, echo, and poweroff: PASS")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
