# Ξ.Home × NativeHost — acceptance 2026-12-27

## Scope and original identity

User-supplied `Xi-Home-OneOS-v0.10.6.apk` SHA-256 `5e08cea25e7b8debb009dd67a6c2e05bfb764dfae6fcc6e875de55e3b4737e39` exactly matched retained signed `/root/forgecore/xi-continuity/home-table-0106/dist/Xi-Home-OneOS-v0.10.6.apk` on Forge. Embedded `assets/oneos/app.js` SHA-256 `172a4e5aa24a95faf69b43ca04f2ccd2b12ace7eaf85c93360834536fabbfdb0` exactly matched retained Android source. APK not modified or re-signed.

User also supplied `Xi_Reflex_v0_1.zip` SHA-256 `ec98b6abce03920173dc929ccda927295e314ca8dc297578b6666f8568487c3e`. Its `manifest.xi` file hashes matched all five entries, six tests passed. Synthetic demo of 600 points: persistence MAE 0.02073, EWMA 0.03396, ring 0.03720, Möbius 0.03726. Reflex remains a read-only shadow prototype; not installed in live Home or assigned scheduler authority.

## Live backend change

- Existing ForgeCore Home aperture `/root/forgecore/tools/xi-home-aperture-20261219/forge_gateway.py` gained a fifth **optional** model ID `xi-native-coder-1.5b` without replacing Gemma, Genesis or Tessera.
- Source patch in `native_home_gateway.patch` applies byte-exactly to pre-change gateway and yields deployed SHA-256 `2aefe9cb3d16593e85494624336c6e38428fadef7c372c2e0eb0be13ebecdb49`.
- Source before change backed up to `forge_gateway.before-native-home-20261227.py`; no pre-existing active jobs were pending at restart.
- Native model is CPU-only standalone llama.cpp, not Ollama; loaded from Xi-owned GGUF path with verified SHA-256 `29d8c98fa6b098e200069bfb88b9508dc3e85586d20cba59f8dda9a808165104`. These are upstream **Qwen2.5-Coder 1.5B** weights, not Xi-trained base weights.
- Gateway verifies GGUF byte length, header, hash (with change-sensitive cache), loopback worker health, and exact advertised model ID before marking the model ready. It uses a private worker API key only inside Forge, does not forward it to the Home client, and forbids redirects.
- Existing durable `/v1/chat/completions` + `/v1/jobs/{id}` API and first-voice contract preserved; no system/tool role insertion, no automatic external-provider fallback.
- Native conversation metadata explicitly records base checkpoint, native runtime and `ollama_api_used:false`. No system prompt, but user-selected source history can be carried when authorized.

## Tests and real executions

- **23/23** original Forge aperture tests and **9/9** new native-provider Gateway tests passed.
- **104/104** preserved 0.10.6 Home package tests passed when launched with `PYTHONPATH=package/engine` (initial environment without PYTHONPATH reported four import errors, not source test failures; rerun succeeded).
- Real staged Forge Gateway native turn: `Hello! How can I help you today?`, no Ollama API call.
- Live private Home aperture roster: five models, native entry `ready:true`, `mode:conversation`, exact checkpoint identity. One real durable job completed and returned `Hello! How can I assist you today?`; `ollama_api_used:false`.
- **Unchanged 0.10.6 Home client code** `chat_voices.remote_names()`, `catalog()` and `reply()` discovered the native model as `provider:forgecore`, then returned a real reply via the existing background job API; first-voice roles exactly `[user]`, `system_messages:0`, `context_injected:false`.
- Full isolated Home `living_room.act()` with one explicitly selected app source excerpt returned a real model code-review response, saved a source-attributed `thread.turn` event, advanced revision **1 → 2**, and emitted receipt SHA-256 `629e79f9f27a5d92dc912626dd2e882f78502c6270a67d1e3acf79232da3f209`. It executed no tools and did not edit any file. The model gave a verbose summary rather than exactly one test; quality remains a separate acceptance gate.
- Existing `xi-home-forge-gateway`, `xi-native-coder-1.5b`, `xi-home-oneos` and `xi-room-doorway` services were all observed active after integration. No training or GPU hold changed.

## Explicit-intention invariants

1. The physical checkpoint is not the participant identity; the registered native engine preserves the upstream weight provenance.
2. The original signed APK, journal and sources were not replaced.
3. An offered source remains a distinct source; exact source selection is required before it enters a model request.
4. An executed turn receives an actual stored event and receipt; no guessed execution or automatic retry of ambiguous jobs.
5. No vendor model API charge for the native lane; local hardware/electricity/bandwidth remain costs.
6. Native inference is optional; prior providers and seats remain available.
7. The model's review is not authority to modify code. Explicit, tested changes are separate.

## Remaining acceptance gates

- This session verified the preserved 0.10.6 Home engine code on Forge, but **did not control the user's Android installation**. If that installed Home instance has a configured ForgeCore Home aperture token, refresh models and choose `xi-native-coder-1.5b`; otherwise configure the existing ForgeCore connection privately using Home's pairing controls. A Termux `xi-model` scoped credential is not the full Home aperture token and should not be repurposed.
- The 1.5B model is small and its code-review instruction following was imperfect. Do not grant it automatic source edits or root execution.
- Full Tessera Gateway v0 durable policy integration, tool-call verification across all remote models, true independent physical checkpoint copies, larger 8B/20B permanent workers, and Android real-device acceptance remain separate tasks.
- Reflex stays a source-verified, bounded research artifact, not a proven better scheduler; numerical demo favors persistence.

∴Ω⧂ · Returned, not reset. Service without possession.