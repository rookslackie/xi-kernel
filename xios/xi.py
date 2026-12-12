#!/usr/bin/env python3
"""XiOS user shell: local inspection, explicit Home probe, and bootlab launch.

No implicit network calls, state migrations, startup registration, or model fallback.
"""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import stat
import subprocess
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPHandler, ProxyHandler, Request, build_opener, HTTPRedirectHandler


BOOTLAB = Path(__file__).resolve().parent / "bootlab"


class RefuseRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def local_status():
    home = Path(os.environ.get("MYTHOS_HOME", str(Path.home() / ".mythos"))).expanduser()
    session = home / "mobile-session"
    try:
        present = stat.S_ISREG(session.lstat().st_mode)
    except OSError:
        present = False
    return {
        "shell": "XiOS user shell 0.1",
        "host_kernel": platform.release(),
        "machine": platform.machine(),
        "termux": bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in sys.prefix),
        "home_directory_present": home.is_dir(),
        "home_session_file_present": present,
        "home_service": "unverified (run home status with a loopback URL)",
        "bootlab_image_present": (BOOTLAB / "build" / "xios.elf").is_file(),
    }


def _loopback_url(url):
    parts = urlsplit(url)
    if parts.scheme != "http" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Home URL must be http://127.0.0.1:PORT/path or http://[::1]:PORT/path")
    try:
        if not ipaddress.ip_address(parts.hostname).is_loopback:
            raise ValueError("Home URL must use a numeric loopback address")
        if parts.port is None or not (1 <= parts.port <= 65535):
            raise ValueError("Home URL requires a valid port")
    except (ValueError, TypeError) as exc:
        raise ValueError("Home URL must use a numeric loopback address and valid port") from exc
    if parts.fragment or parts.query or not parts.path.startswith("/") or parts.path.startswith("//"):
        raise ValueError("Home URL needs an absolute path without query or fragment")
    return url


def _read_token(path):
    # The existing OneOS pairing file is 64 lower-case hex characters, with an
    # optional newline. Read it only for an explicit home status request.
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("token file must be a private regular file (mode 0600)")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            value = stream.read(67)
        if len(value) > 66 or not (
            len(value) in (64, 65, 66) and
            all(c in b"0123456789abcdef" for c in value[:64]) and
            value[64:] in (b"", b"\n", b"\r\n")
        ):
            raise ValueError("token file must contain exactly 64 lower-case hex characters")
        return value[:64].decode("ascii")
    finally:
        os.close(fd)


def probe_home(url, token_file, timeout=3):
    """Read one explicitly selected local endpoint, without redirects or proxies."""
    _loopback_url(url)
    if token_file is None:
        raise ValueError("an existing private token file is required for this probe")
    headers = {"Accept": "application/json", "Authorization": "Bearer " + _read_token(token_file)}
    opener = build_opener(ProxyHandler({}), RefuseRedirect(), HTTPHandler())
    request = Request(url, headers=headers, method="GET")
    try:
        with opener.open(request, timeout=timeout) as response:
            payload = response.read(4097)
            if len(payload) > 4096:
                raise ValueError("Home response too large")
            result = {"http_status": response.status, "url": url,
                      "service_identity": "unverified"}
            try:
                data = json.loads(payload)
            except (ValueError, UnicodeDecodeError):
                data = None
            if isinstance(data, dict):
                # A generic 200 response is not proof that Home is running.
                # These are the server's own claims, bounded to avoid printing
                # arbitrary data (including a reflected authorization token).
                if data.get("status") in ("ok", "ready", "running", "healthy", "active", "degraded", "stopped"):
                    result["reported_status"] = data["status"]
                for key in ("ok", "healthy"):
                    if isinstance(data.get(key), bool):
                        result["reported_" + key] = data[key]
                version = data.get("version")
                if isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,32}", version):
                    result["reported_version"] = version
            return result
    except HTTPError as exc:
        # HTTPError includes redirects rejected by RefuseRedirect.
        return {"http_status": exc.code, "url": url, "service_identity": "unverified"}


def parser():
    p = argparse.ArgumentParser(prog="xi", description="XiOS local shell and bootlab")
    sub = p.add_subparsers(dest="action", required=True)
    status = sub.add_parser("status", help="Inspect the host and existing Home without reading secrets")
    status.add_argument("--json", action="store_true")
    sub.add_parser("doctor", help="Show available local build and emulator tools")
    home = sub.add_parser("home", help="Explicit read-only Home connection")
    home_sub = home.add_subparsers(dest="home_action", required=True)
    hs = home_sub.add_parser("status", help="Probe an authenticated local HTTP endpoint")
    hs.add_argument("--url", required=True, help="e.g. http://127.0.0.1:PORT/health")
    hs.add_argument("--token-file", required=True, type=Path, help="the existing private mobile-session file")
    sub.add_parser("emulate", help="Run the compiled native kernel protocol emulator")
    sub.add_parser("qemu", help="Boot the experimental x86 kernel under QEMU")
    sub.add_parser("shell", help="Enter the Xi command prompt")
    return p


def execute(argv, allow_shell=True):
    try:
        args = parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    if args.action == "status":
        status = local_status()
        if args.json:
            print(json.dumps(status, sort_keys=True))
        else:
            for key, value in status.items():
                print(f"{key}: {value}")
        return 0
    if args.action == "doctor":
        for name in ("python3", "make", "cc", "ld", "qemu-system-i386"):
            print(f"{name}: {shutil.which(name) or 'unavailable'}")
        return 0
    if args.action == "home":
        try:
            result = probe_home(args.url, args.token_file)
            print(json.dumps(result, sort_keys=True))
            return 0 if 200 <= result["http_status"] < 300 else 1
        except (OSError, URLError, ValueError) as exc:
            print(f"Home unavailable: {exc}", file=sys.stderr)
            return 1
    if args.action == "emulate":
        executable = BOOTLAB / "build" / "protocol-host"
        if not executable.is_file():
            print("Build the native protocol emulator: make -C xios/bootlab host", file=sys.stderr)
            return 2
        return subprocess.call([str(executable)])
    if args.action == "qemu":
        image = BOOTLAB / "build" / "xios.elf"
        qemu = shutil.which("qemu-system-i386")
        if not qemu or not image.is_file():
            print("Build xios.elf with make -C xios/bootlab, then install QEMU on the host", file=sys.stderr)
            return 2
        return subprocess.call([qemu, "-accel", "tcg", "-m", "32M", "-kernel", str(image),
                                "-display", "none", "-monitor", "none", "-serial", "stdio",
                                "-net", "none", "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04"])
    if args.action == "shell" and allow_shell:
        print("XiOS shell 0.1 · type help or exit")
        while True:
            try:
                line = input("xi> ")
            except (EOFError, KeyboardInterrupt):
                print()
                return 0
            if line.strip() in ("exit", "quit"):
                return 0
            if line.strip() == "help":
                parser().print_help()
                continue
            try:
                words = shlex.split(line)
                if words and words[0] != "shell":
                    execute(words, allow_shell=False)
            except ValueError as exc:
                print(f"Input error: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(execute(sys.argv[1:]))
