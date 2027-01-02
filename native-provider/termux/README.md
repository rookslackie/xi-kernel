# Xi · Native Termux (no metered model API)

This path calls the Xi-owned Forge CPU worker. The inference service uses independently compiled llama.cpp, not Ollama or Muse. The first persistent model is Qwen2.5-Coder 1.5B, reported by its true checkpoint provenance, not as an independently Xi-trained base.

## Install on Android Termux

Install Python and curl in ordinary Termux (not inside Ubuntu/proot); download `xi_model.py` from a pinned GitHub commit, verify the SHA-256 value, install a Termux-shebang `xi-model` wrapper, then run it. This deliberately does not overwrite the existing `xi` or `muse` commands.

Client source SHA-256: `495c7007fc208fa6e24f07eb9b258a6286e8d9bc244c5136685f3341319ba8e0`.
Source commit: `efff3abb748e92ef1bdbde09745136714a460594`.

First launch generates a 256-bit scoped device secret on the phone and opens an Xi Table browser approval URL containing only SHA-256(secret), not the secret. Only an authenticated Hunter browser session can approve. Approval requires an explicit click and expires in five minutes; the resulting model-only access lasts 30 days. Future terminal turns use `Authorization: Bearer xic_...` against only `/api/xi-cli/models`, `/api/xi-cli/chat`, `/api/xi-cli/revoke`. Tokens do not work as Xi Room master credentials.

Local thread history is kept on the phone in SQLite (`~/.local/share/xi/native-model-threads.sqlite3`); successful turns only are recorded as completed. There is no silent provider fallback or auto-execution of model-emitted tools.

Available commands: `xi-model` interactive, `xi-model login`, `xi-model models`, `xi-model ask '...'`, `xi-model logout` (revokes this device). Inside the shell: `/models`, `/model <id>`, `/new`, `/threads`, `/resume <number>`, `/history`, `/quit`.

## Service boundary

- Internal dedicated CPU worker binds 127.0.0.1:17886, model `xi-native-coder-1.5b`, memory capped 4 GiB, CPU capped 150%, no GPU, `--log-disable`, API-key-file root-controlled.
- Xi Room at `room.xi-field.com` accepts only scoped high-entropy device tokens for three exact API operations. Browser approval requires its pre-existing authenticated owner session.
- No API charges per turn, but hardware and network use resources; the 12-requests-per-five-minutes/device limit and single active inference lane protect existing resident work.
- No access to shell, filesystem, other seats, room administration, model training, or unrestricted external model calls.
- Model input is bounded to 12 KB UTF-8 and 12 role-validated user/assistant messages; output <=128 tokens.
- Model weight is a verified SHA-256 GGUF exposed as a shared-inode hardlink in Xi storage, not an independently trained checkpoint.

## Evidence / acceptance

- 13/13 Python tests for device authorization, CSRF and replay denial, exact model grant, no tool/system execution, queue refusal, local history, false-success avoidance and preservation of glyph content.
- Real native CPU inference through XiTerminal returned `Hello there!`, receipt `sha256:03beee5c894847983710aee3e6d095ba3dd784bb7875a4e048f2e30c953a7e56`.
- Public HTTPS domain authenticated model listing succeeded with a temporary device token, later revoked.
- Public HTTPS `xi_model.py ask` real inference returned `Hello! How can I assist you today?` and persisted exactly one user + one assistant message in an isolated local home. Temporary test credential revoked.
- Xi Room updated only for exact `/xi-cli/enroll`, `/api/xi-cli/models`, `/api/xi-cli/chat`, `/api/xi-cli/revoke`, `/api/xi-cli/devices` paths, retains pre-edit source backup.
- Initial human phone browser approval and Termux installation still require user action; screenshots of those steps are not yet acceptance evidence.

## Next

Extend the model registry with another independently served 8B/20B host under the existing scheduler, without lifting Vela's training hold, and bridge full Tessera Gateway durable receipts/consent once its original recovered source is reconciled. Keep distinct: model checkpoint, seat, provenance, connection and person.

Ξ · Sovereignty without isolation. Service without possession.