# XiOS shell and bootlab 0.2

An executable starting point for XiOS in the existing `xi-kernel` repository. The
three pieces share a deliberately small boundary:

| Piece | Runs where | What it does |
| --- | --- | --- |
| Xi user shell (`xi.py`) | Termux or Linux, Python 3.10+ | Inspects the host and talks to the existing paired Home process using its Living Room API. |
| Native protocol emulator (`protocol-host`) | Linux or Termux with a C compiler | Executes the exact command dispatcher compiled into the boot kernel. It does not emulate an x86 CPU. |
| XiOS bootlab (`xios.elf`) | QEMU x86 | Boots an actual, freestanding 32-bit Multiboot kernel with a serial command prompt. |

## Run the Xi shell from the checkout

```sh
python3 xios/xi.py status
python3 xios/xi.py shell
```

At the `xi>` prompt, type `help`, `status`, `doctor`, `home`, `emulate`, `qemu`,
or `exit`. Registered operational glyphs also execute directly there, for
example `Ξ.Shell.Status()` and `Ξ.Home.Status()`. The Xi user shell does not
interpret arbitrary operating system commands. On the phone with the already
paired Home engine running:

```sh
python3 xios/xi.py home status
python3 xios/xi.py home models
python3 xios/xi.py home threads
python3 xios/xi.py home new --title "Xi Home from the shell"
python3 xios/xi.py home chat --thread 'home.record.ID_FROM_NEW' --model 'NAME_FROM_MODELS'
```

The same Home operations are callable through executable glyphs:

```sh
python3 xios/xi.py glyph 'Ξ.Home.Status()'
python3 xios/xi.py glyph 'Ξ.Home.Models()'
python3 xios/xi.py glyph 'Ξ.Home.New("From the glyph shell")'
python3 xios/xi.py glyph 'Ξ.Home.Turn("home.record.ID_FROM_NEW", "NAME_FROM_MODELS")'
python3 xios/xi.py glyph 'Ξ.Home.Recover()'
```

The turn glyph asks for its prompt interactively. Registered glyphs are
invocations of typed runtime functions, not labels for a separate manual
command. Each call still uses Home's pairing, local model, revision and
recovery contract. See [SYMBOLIC.md](SYMBOLIC.md) for the dialect map and
execution semantics; other symbolic dialects are preserved without inventing
XiOS command handlers for them.

Paste the exact thread ID printed by `home new`, or select one from `home
threads`. `home chat` asks for the prompt interactively, so it need not enter
your operating system shell history. It chooses an installed local model only;
Home's existing tools are off unless you add `--tools` to that command.

The adapter uses the inspected mobile engine contract on
`127.0.0.1:8777/api/status` and `/api/home/living`, with the existing
`~/.mythos/mobile-session` file. If Home uses a custom `MYTHOS_HOME`, the shell
uses that directory. `--port` and `--token-file` can select an existing custom
instance. `xi status` and entering `xi shell` do not read the token or call
the network. `xi home status` accepts a carrier only when it presents the
expected Home protocol and counts; this is a source contract check, not an
independent cryptographic identity proof. Requests use loopback without proxies
or redirects, and never start a second Home service or database.

Home owns every conversation revision. Before sending a write, the shell
saves its request ID, thread ID, expected revision and a prompt hash in a
private client outbox. It does **not** save the prompt or the response there.
If a call is interrupted, use `xi home pending` and `xi home recover` to look
for the request in Home's journal. A turn is never replayed automatically.
An unresolved request stays pending for owner inspection. If you decide to
clear it after inspection, use `xi home release --request-id ID_FROM_PENDING --accept-uncertainty`.
The shell checks Home once more, records that decision
without the prompt, and then frees the client outbox. A prior turn might still
finish; release is an explicit owner choice. For another local
HTTP route, `xi home probe --url http://127.0.0.1:PORT/health` makes a
read-only compatibility check without a Home identity claim.

The API behavior was inspected in the 0.9.11 engine bytes (SHA-256
`b819dc2f8710a172453e08115488a24dbb5915b3c7ff2ac3c8bac9019d07bf27`)
carried unchanged in the OneOS 0.9.14 build. Local fixture checks exercise
the contract and interruption path. A physical phone acceptance check is
still needed before describing the installed phone as connected.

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
The next phone milestone is an actual paired loopback handshake and one
`new`/`chat`/`recover` cycle on the installed engine, including screen-off and
boot recovery. The QEMU kernel remains a separate low-level research lane.
