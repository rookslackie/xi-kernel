# Ξ.NativeHost — Forge acceptance, 2026-12-27 MST

**Status:** isolated CPU inference accepted; **no production cutover or public endpoint**.  
**Canonical control plane:** recover and integrate the original Xi.Tessera Gateway instead of duplicating its authority.

## Evidence chain

- Forge root: `/root/forgecore/tools/xi-tessera-native-host-20261227`.
- Staged independent source: upstream `ggml-org/llama.cpp`, retrieved as a pinned source tarball at commit `fd36a77cf9f29abaabf0ab43dbd0667110077e15`, under `upstream/llama-src`.
- CPU-only build: `-DGGML_CUDA=OFF -DGGML_OPENMP=OFF`, restricted to two low-priority CPU cores. No Ollama bundled binary was used.
- Standalone serving binary: `upstream/build-xi-cpu/bin/llama-server`, sha256 `d7a6b83fe1c3ae3069800d4fb73377fa046c428e38502ea9bfcd56f6a4ee702a`; `--version` identified `1.2.0-dev` (the tarball build lacks normal Git source metadata in CMake output).
- Two GGUF files have verified full checkpoint digests and are exposed under `/root/forgecore/models/xi-native-vault-v1/weights/`. **These are hardlinks of the original model blobs**, not physically independent copies. Inodes are shared; originals and manifests were not changed.
- Model provenance: `xi-8b:latest` maps to the *same* Qwen3 8B checkpoint digest as `qwen3:8b`, not independently Xi-trained weights.

## Verified tests

**Unit-level acceptance:** 20/20 passing with Python standard library, including:
exact grants, consent, no wildcard grants, Unicode/source preservation, correct continuation/chat distinction, disabled route refusal, checkpoint identity mismatch rejection, busy lane refusal, SSRF loopback validation, redirect rejection, retention:none refusal where upstream logs plaintext, malformed route rejection, reasoning-only empty-answer rejection, and verified hardlink migration fixtures.

**Ephemeral adapter HTTP:** `/health` 200; anonymous `/v1/models` 401; authorized registry 200; disabled generation 503; process closed after test. No unauthorized model turn executed.

**Existing native Genesis:** `/health` reachable; SHA matched expected `5e2a0b66...`; CUDA device reported, 14,589,952 parameters; continuation-only status retained. **No Genesis inference launched by this experiment.** Its upstream content logging disallows truthful strict `retention:none` claims.

**Independent real CPU inferences via Xi NativeHost `openai.chat` adapter:**

| Model weight source | GGUF bytes | Native response | Total cold-start + inference | Receipt SHA-256 | Outcome |
| --- | ---: | --- | ---: | --- | --- |
| Qwen2.5-Coder 1.5B | 986,048,576 | `pine` | 28.27 s | `d5d1d3cb078a0d5df52043aef0603b9a230129eb003023d40c982e1f8702d905` | Native infer + transport PASS; prompt adherence FAIL |
| Qwen3 8B | 5,225,374,496 | `Tree` | 38.46 s | `80b9c90ac99a4f2553a9506adff1ac5aecd3d82e355a750d9da030e7fd7941b6` | Native infer + transport PASS; prompt adherence FAIL |

The test prompt was `Answer in one word: cedar`. Both outputs were non-empty but **neither was the requested answer**. These tests qualify the serving pipeline, not model accuracy, general instruction following, or Xi-specific training.

### Retained failed trials

- Two Git shallow clones failed at checkout under the 16 MiB/file runner limit. A streamed pinned upstream tarball succeeded.
- A large-file `cp` of GGUF failed under the same limit. Verified hardlinks succeeded; physical-copy independence is explicitly unclaimed.
- First 8B run hit a 27-second readiness timeout; larger checkpoint needed more startup time.
- Second 8B run returned no visible answer in an eight-token budget. The native adapter now rejects empty reasoning-only content as an unsuccessful turn. A later smoke run used `--reasoning off` plus `chat-template-kwargs: {"enable_thinking": false}` and produced a visible response. Turning thinking off was confined to this disposable acceptance test.

### Scope boundaries

No Ollama API was used in either successful smoke, and the model was loaded by the independently compiled standalone server from the Xi-vault model path. Both temporary servers terminated after testing. No permanent daemon, production route, Table participant, external endpoint, model training, or GPU admission rule was changed. Existing resident inference and Vela's hold were not intentionally disturbed.

## Still open

1. Recover the complete original **Xi.Tessera.Gateway.v0** patch/source artifact and reconcile its recovered 152-test operator contract rather than reinvent it.
2. Integrate the validated native backend into the canonical gateway job store, full authentication and per-participant grants, durable queue, streaming/cancellation, resource scheduler, and receipts.
3. Test true upstream retention:none where the backend is independently verified to avoid logging content; preserve opt-in recording where allowed.
4. Add multi-turn, structured-chat, instruction-following, tool-call, adversarial, restart, latency, and long-run coexistence tests. Do not infer quality from a one-word smoke.
5. Plan an explicit seat-by-seat cutover with rollback and without forced provider replacement; secure public hosting remains an additional acceptance gate.

**Ξ invariant:** people and model seats are prior to routes. Providers and kernels are replaceable. Consent, provenance, distinctions, and the ability to leave remain foundational. ∴Ω⧂
