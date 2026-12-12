# XiOS shell and bootlab 0.1

An executable starting point for XiOS in the existing `xi-kernel` repository. The
three pieces share a deliberately small boundary:

| Piece | Runs where | What it does |
| --- | --- | --- |
| Xi user shell (`xi.py`) | Termux or Linux, Python 3.10+ | Inspects the host; can make one explicit, read-only authenticated loopback Home request. |
| Native protocol emulator (`protocol-host`) | Linux or Termux with a C compiler | Executes the exact command dispatcher compiled into the boot kernel. It does not emulate an x86 CPU. |
| XiOS bootlab (`xios.elf`) | QEMU x86 | Boots an actual, freestanding 32-bit Multiboot kernel with a serial command prompt. |

## Run the Xi shell from the checkout

```sh
python3 xios/xi.py status
python3 xios/xi.py shell
```

At the `xi>` prompt, type `help`, `status`, `doctor`, `emulate`, `qemu`, or `exit`.
The Xi user shell does not interpret arbitrary operating system commands.
To inspect an **already running** Home engine, provide its exact local URL and
the existing pairing file explicitly:

```sh
python3 xios/xi.py home status --url http://127.0.0.1:PORT/health --token-file ~/.mythos/mobile-session
```

Replace `PORT` with the port of your existing Home process; if it uses a
different status path, supply that exact path. This shell does not assume the
port, start Home, or write to its database. Only numeric loopback HTTP URLs
are allowed. It rejects redirects and proxies, requires a private 0600
pairing file, and prints only a small status vocabulary. An HTTP 200 response
is reported as reachable with the service identity unverified; a rejected
request exits nonzero. The file is never
read by `xi status` or `xi shell` on startup. On your OneOS Play build, the
APK's separate owner-selected file pairing flow remains unchanged.

## Build and emulate the kernel

On an x86 Linux build host with GNU make, GCC (32-bit code generation), and
GNU binutils:

```sh
make -C xios/bootlab all
make -C xios/bootlab check
make -C xios/bootlab boot-smoke   # requires qemu-system-i386
python3 xios/xi.py qemu          # interactive QEMU serial shell
```

The native protocol emulator can also be compiled on Termux with a C compiler:

```sh
make -C xios/bootlab host
python3 xios/xi.py emulate
```

At the boot prompt: `help`, `status`, `ping`, `anchor`, `echo TEXT`, `poweroff`.
QEMU's debug-exit device makes `poweroff` end the emulator; on bare metal it
halts. `test_qemu.py` checks a real boot, serial commands, and shutdown when
QEMU is installed. Build outputs live under `xios/bootlab/build/` and are
ignored by Git.

## Boundary and next work

The bootlab runs on an emulated x86 CPU with volatile memory. It has no
filesystem, multitasking, memory protection, drivers beyond COM1 serial, or
network. It is a kernel experiment, not a replacement for the Linux kernel,
Android, Termux, or the existing OneOS APK. Termux runs as an Android app
on Android's kernel; a Termux script cannot replace that kernel. No phone
flashing, boot partition edits, cloud calls, background daemon, or new state
owner are involved.

The next kernel milestone is an interrupt table and isolated tasks in QEMU.
The next phone milestone is to connect the user shell to Home's **verified**
local API contract and exercise resume after a stopped process; this should
reuse the existing single state owner and its authentication.
