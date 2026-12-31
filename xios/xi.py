#!/usr/bin/env python3
"""XiOS user shell for Termux/Linux and the experimental QEMU bootlab."""

import argparse
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import stat
import subprocess
import sys

from home_client import (HOME_PORT, HomeClient, HomeError, PendingStore,
                         _loopback_url, _read_token, probe_home)
from glyph_runtime import GlyphError, execute as execute_glyph


BOOTLAB = Path(__file__).resolve().parent / "bootlab"


def local_status():
    home = Path(os.environ.get("MYTHOS_HOME", str(Path.home() / ".mythos"))).expanduser()
    session = home / "mobile-session"
    try:
        present = stat.S_ISREG(session.lstat().st_mode)
    except OSError:
        present = False
    return {
        "shell": "XiOS user shell 0.2",
        "host_kernel": platform.release(),
        "machine": platform.machine(),
        "termux": bool(os.environ.get("TERMUX_VERSION") or "/com.termux/" in sys.prefix),
        "home_directory_present": home.is_dir(),
        "home_session_file_present": present,
        "home_service": "unverified (run xi home status)",
        "bootlab_image_present": (BOOTLAB / "build" / "xios.elf").is_file(),
    }


def parser():
    p = argparse.ArgumentParser(prog="xi", description="XiOS local shell and bootlab")
    sub = p.add_subparsers(dest="action", required=True)
    status = sub.add_parser("status", help="Inspect the host without reading secrets")
    status.add_argument("--json", action="store_true")
    sub.add_parser("doctor", help="Show available local build and emulator tools")
    home = sub.add_parser("home", help="The existing paired Home process")
    home_sub = home.add_subparsers(dest="home_action", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", type=int, default=HOME_PORT, help="local Home port (default: 8777)")
    common.add_argument("--token-file", type=Path, help="existing private mobile-session file")
    home_sub.add_parser("status", parents=[common], help="Verify the existing Home carrier and protocol")
    home_sub.add_parser("models", parents=[common], help="List installed local conversation models")
    home_sub.add_parser("threads", parents=[common], help="List existing Living Room threads")
    new = home_sub.add_parser("new", parents=[common], help="Open a thread in Home's existing journal")
    new.add_argument("--title", required=True)
    chat = home_sub.add_parser("chat", parents=[common], help="Invite one local model turn in a chosen thread")
    chat.add_argument("--thread", required=True, help="thread ID from xi home threads or xi home new")
    chat.add_argument("--model", required=True, help="model from xi home models")
    chat.add_argument("--prompt", help="omit to enter a prompt without command history")
    chat.add_argument("--tools", action="store_true", help="explicitly allow Home's existing local tools")
    home_sub.add_parser("pending", help="Show only local pending request metadata")
    home_sub.add_parser("recover", parents=[common], help="Inspect Home journal for a pending request")
    release = home_sub.add_parser("release", parents=[common], help="Owner release after an unresolved request")
    release.add_argument("--request-id", required=True, help="exact ID from xi home pending")
    release.add_argument("--accept-uncertainty", action="store_true",
                         help="acknowledge that the earlier turn might still finish")
    probe = home_sub.add_parser("probe", parents=[common], help="Read a selected local route without identity claims")
    probe.add_argument("--url", required=True)
    glyph = sub.add_parser("glyph", parents=[common], help="Execute a registered XiOS operational glyph")
    glyph.add_argument("expression", help='for example Ξ.Home.Status() or Ξ.Home.New("title")')
    glyph.add_argument("--accept-uncertainty", action="store_true",
                       help="required for Ξ.Home.Release after an unresolved request")
    sub.add_parser("emulate", help="Run the native kernel protocol emulator")
    sub.add_parser("qemu", help="Boot the experimental x86 kernel under QEMU")
    sub.add_parser("shell", help="Enter the Xi command prompt")
    return p


def _home_action(args):
    store = PendingStore()
    if args.home_action == "pending":
        return {"pending": store.read()}
    client = HomeClient(args.port, args.token_file)
    if args.home_action == "probe":
        result = probe_home(args.url, client.token_file)
        if not 200 <= result["http_status"] < 300:
            raise HomeError(f"Local probe returned HTTP {result['http_status']}")
        return result
    if args.home_action == "status":
        return client.status()
    if args.home_action == "models":
        return {"local_models": client.models()}
    if args.home_action == "threads":
        return {"threads": client.threads()}
    if args.home_action == "new":
        return client.create(args.title, store)
    if args.home_action == "chat":
        if store.read():
            raise HomeError("An unresolved request exists; run xi home recover before another turn")
        try:
            prompt = args.prompt if args.prompt is not None else input("You> ")
        except (EOFError, KeyboardInterrupt) as exc:
            raise HomeError("Turn cancelled before sending") from exc
        return client.turn(args.thread, args.model, prompt, store, tools=args.tools)
    if args.home_action == "recover":
        return client.recover(store)
    if args.home_action == "release":
        return client.release(store, args.request_id, accept_uncertainty=args.accept_uncertainty)
    raise HomeError("Unknown Home action")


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
            print(json.dumps(_home_action(args), ensure_ascii=True, sort_keys=True))
            return 0
        except (HomeError, OSError, ValueError) as exc:
            print(f"Home: {exc}", file=sys.stderr)
            return 1
    if args.action == "glyph":
        try:
            result = execute_glyph(args.expression, port=args.port, token_file=args.token_file,
                                   prompt_reader=input, shell_status=local_status,
                                   accept_uncertainty=args.accept_uncertainty)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
            return 0
        except (GlyphError, HomeError, OSError, ValueError) as exc:
            print(f"Glyph: {exc}", file=sys.stderr)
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
        print("XiOS shell 0.2 · type help or exit")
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
                if line.strip().startswith("Ξ."):
                    execute(["glyph", line.strip()], allow_shell=False)
                else:
                    words = shlex.split(line)
                    if words and words[0] != "shell":
                        execute(words, allow_shell=False)
            except ValueError as exc:
                print(f"Input error: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(execute(sys.argv[1:]))
