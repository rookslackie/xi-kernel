# Ξ.Unfold · XiOS from bootlab to resident shell

## Witness and seed

The XiOS v0.1 branch had an executable x86 Multiboot kernel and a Termux/Linux
user shell. The kernel booted and answered through QEMU CI; the shell could
inspect the host and make an untyped read-only HTTP probe. Neither connected
a conversation to Xi Home. Hunter's prior goal is a local shell alongside
the existing OneOS Home, with durable continuity, no hidden provider fallback,
and one state owner.

The Home 0.9.14 build receipt identifies its unchanged engine payload as
SHA-256 `b819dc2f8710a172453e08115488a24dbb5915b3c7ff2ac3c8bac9019d07bf27`.
That digest matches the engine decoded from the saved
`Update-Xi-Home-Returned-0.9.11.py` artifact. Its `mythos/mobile.py` binds
`127.0.0.1:8777`, requires the private `mobile-session` Bearer token, and
answers `/api/status` with `carrier=xi-home` and `protocol=3`. Its
`mythos/living_room.py` exposes a revision checked, idempotent thread API at
`/api/home/living`. `mythos/home_integrations.py` and `mythos/home.py` show
the durable request and revision receipts.

## State gate

| Element | State | Boundary |
| --- | --- | --- |
| x86 kernel serial prompt | Enacted in QEMU CI | Separate guest, volatile memory. |
| Android/Termux Home API contract | Recovered from exact engine bytes | A source inspection, not a live phone response. |
| Shell to Home adapter | Enacted in the repository; simulated against local fixture | Real phone connection not observed. |
| Interrupted turn recovery | Simulated against a fixture that commits then drops the response | The same request ID is not sent twice. |
| Installed phone state | Open gap | No phone shell or pairing file was accessed. |

## Chosen form

XiOS grows as **one Home state owner with several clients and test beds**.
Termux and Linux carry the `xi` shell. The existing Home process owns memory,
model selection, tools, and receipts. QEMU runs an independent hardware kernel
lab, whose command dispatcher can be compared with a native protocol emulator.
The shared boundary is a typed, authenticated, revision checked request, not
a duplicate database or a narrated kernel capability.

This closes the first useful loop: choose a live local model, open a Home
thread, invite one turn, and recover its receipt after a lost response. The
shell stores only the minimum pending request metadata needed to prevent
silent replay. The stronger counterexample is an inference that began but did
not commit: Home may retain a reservation without a visible thread event.
The shell then leaves the request unresolved and blocks automatic retry.

## Continuation

Run `python3 xios/xi.py home status` in the already paired phone Termux. A
matching carrier/protocol and the local model inventory are the entry gate.
Next, open a thread and make one owner chosen local turn. If the process dies
or the connection drops, inspect `home pending`, then `home recover`. Until
this occurs, the phone runtime remains unverified; the repository and CI
receipts establish only the source contract and emulator behavior.
