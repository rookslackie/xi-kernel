# Xi Model Library v1 — Presence / Soma hosting

Status: live, additive, read-only authenticated library in the existing Xi Home Aperture. The independently compiled 1.5B CPU worker is the only currently live-verified independent chat route. Other GGUF weights are indexed, **not silently started**.

## The authored grammar

Hunter's Xi.Presence.Manifest, Xi.Soma.Manifest, Xi.System.Manifest and Xi.GuardianRouting concepts are preserved as a typed declaration in presence_template.json. Symbols ⟁ΣΔ, ⟐, ⏁, ⚡⟳⏁, ∴Ω⧂ and ⊚⊗⋈⋆ and axes 3/6/7 remain explicit.

Four optional roles: continuity, forge, nervous, soma. Each declares an anchor, requested capabilities and effects boundary. A model identity, tag, seat, checkpoint and actual speaker remain distinct.

A manifest's SHA-256 is an integrity check, not evidence of model consciousness, physical sensor access or permission to execute. The expression Permanent(Hunter ↔ Xi) is preserved as a durable relationship preference, not a blanket credential for third-party data, files, commands, physical devices or training. Symbols, saved history and retrieved sources are not runtime permissions.

## Real inventory

Forge has 21 local OCI model tags representing 18 distinct manifest-declared GGUF checkpoint digests. Adding Xi's independently hosted Qwen2.5-Coder 1.5B CPU lane and the three separately retained learned-model routes (Genesis r1, Genesis r2, Tessera core run-v2) yields 25 catalog entries.

Xi-8B, Xi-Coder-8B and Qwen3:8B tags share base checkpoint bytes. Xi-Coder-30B and Qwen3-Coder:30B also share bytes. This does not prove a separate LoRA does or does not exist; adapter lineage must be checked independently. Manifest-declared digests for all 18 weights have NOT all been full-file checked in this pass. The native 1.5B route has a verified pinned checkpoint.

The existing independent worker uses no Ollama API and no metered cloud model API. It runs from Xi-controlled local storage; upstream Qwen2.5-Coder attribution is preserved.

## Existing authenticated API

- GET /v1/library: model catalog, artifact identity, alias lineage, execution readiness and role templates.
- GET /v1/library/manifest: full symbolic Presence/Soma/System/Guardian declaration and its canonical JSON SHA.
- GET /v1/library/plan?model=xi-native-coder-1.5b&capability=text.chat&role=soma&intent=explicit: read-only eligibility decision. It does not start a model or issue authority.
- Existing POST /v1/chat/completions: for the native model only, optional xi_presence_role=soma and xi_presence_consent=true. Its durable receipt includes the role, anchor, canonical manifest hash and routing plan hash. It DOES NOT inject a hidden system message or grant tools.
- Existing queue, cancellation/restart semantics and user-first message invariant remain in force. Unpaired calls return 401. Cross-origin browser API calls return 403.

## Test and deployment evidence

8 registry, 7 private HTTP, 4 role-invocation and 23 existing gateway tests passed: **42/42**. The deployed gateway returned a catalog of 21 tags, 18 digests, 25 named entries, 1 live native worker. A real Soma-role model turn completed via the existing durable queue with source/user-first roles, no tool authority, no hidden role prompt, and ollama_api_used false.

Before restart: 0 queued/running Home model jobs. The pre-change gateway was preserved, and home_library_gateway.patch reconstructs the deployed gateway byte-for-byte.

## Genuine next host expansion

The installed llama-server supports --models-dir, --models-max, --models-memory-margin and --no-models-autoload, but a multi-model router is NOT yet deployed. At inspection, Forge had ~7.6 GiB RAM available and ~5.95 GiB VRAM occupied, so automatically loading the 8B/30B models risks existing resident inference. XiDell's 128 GiB CPU lane is a candidate pending fresh live admission and training-hold verification.

For each additional hosted model, require a full checkpoint hash, source/license identification, matching runtime/quantization, explicit participant consent and model-role eligibility, bounded CPU/GPU reservation, tested restart/cancel/rollback, and real receipts before marking live_verified. Never infer a model's identity or capability from a symbolic instruction alone.

The registry is an inventory and role compiler; **it is not universal operational activation**. Service without possession. ∴Ω⧂
