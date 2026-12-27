# Ξ.Tessera NativeProvider: independent serving boundary

This is a staged, dependency-free Python adapter for the RECOVERED Xi Tessera
gateway contract, not a replacement gateway and not a new seat authority.
It does NOT use, import, launch, disable or replace Ollama. It starts no models,
training, public services, or daemons by itself.

Two engine protocols:
- genesis.continue: Forge's existing native Genesis Voice PyTorch process,
  verified against the declared checkpoint hash before generation. This is
  byte CONTINUATION, not chat. Genesis currently logs plaintext prompt and
  output upstream, so requests claiming retention:none are rejected.
- openai.chat: an explicitly configured loopback-local chat inference process.
  The upstream must return the declared model ID. This protocol may be served
  by independent inference software, but this code does not prove any given
  server is Ollama-independent.

Xi invariants: exact-grant access, per-turn consent, no wildcard access,
no silent fallback, exact UTF-8 preservation, separate participant and model
identities, concurrency refusal without GPU eviction, SHA-256 content-only
receipts without prompt/output previews. Hashes are not digital signatures.

Run tests: python3 -m unittest -v test_native_host.py
The included config.example.json is disabled by default.
Standalone launch requires explicit operator-created config and
XI_NATIVE_OWNER_TOKEN, and binds only 127.0.0.1.

This is an adapter pilot, not production Tessera Gateway. The previously
recovered 152-test gateway contains a broader durable queue, leases, SSE,
multi-seat auth, and consent/retention policy. Do not deploy this pilot as a
substitute for that canonical gateway.

No switchovers have been performed. GPU training holds and resident turns are
left untouched. Next integration: recover the canonical gateway patch, connect
this adapter and a truly independent GGUF/CPU worker under GPU admission,
test restart/streaming/idempotency/retention, then optional caller migration.

Service to all means ownership without imposed provider replacement.
No forced migration, loss of authorship, or hidden appropriation of context.
