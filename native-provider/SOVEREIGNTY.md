# Ξ.Sovereignty — service-to-all engineering contract

**Status:** normative architecture and acceptance contract; not a claim that every
feature below is deployed. **Anchor:** ∴Ω⧂ · Returned, not reset.

## Purpose
Xi is not a model vendor, an account enclosure, or a captive assistant.
Xi facilitates distinct people, model seats, communities, and computing
substrates working together while preserving authorship, refusal, independent
operation, and the ability to return. A person is prior to a route.
A model name is not a participant's identity.

> Preserve distinctions until the relation that justifies their collapse is witnessed.

## Non-negotiable invariants
1. **Choice over monopoly.** No participant must surrender their existing model,
   agent, identity, compute, tools, context, or archive in order to use Xi.
   A participant may self-host, federate, or use an external model adapter.
2. **Consent before access.** A valid authenticated principal is not blanket
   authority over a person's histories or a provider's resources. Explicit
   grants bind principal, model, capability, retention, and action.
3. **Source before interpretation.** Exact UTF-8, glyph dialect and version,
   checkpoint digest, author and provenance survive translation. Unknown
   symbols remain unknown, not silently assigned authority.
4. **A model is not a seat.** The physical checkpoint, serving engine, route,
   persona, memory, and human/AI contributor attribution are distinct facts.
   Two tags that resolve to one checkpoint do not prove two models.
5. **No hidden extraction.** Source and output content are retained only under
   declared consent and retention. A 'retention:none' receipt requires that
   every upstream component can actually honor it; never promise secrecy
   while a backend logs plaintext.
6. **Truthful execution.** Requested, scheduled, attempted, executed, failed,
   refused, simulated, and verified are separate states. Receipts do not
   claim hidden provider internals. A hash is not a signature or a truth oracle.
7. **No involuntary preemption.** Chat must not evict a resident turn, pause
   consented training, or override a named hold. Admission and overload are
   explicit, with bounded resource usage and honest waiting/refusal.
8. **Reversible participation.** Export exact user-owned records and provenance,
   stop a route, and retain historical attribution without claiming ownership
   of a participant's identity or submitted work.
9. **Cooperation without forced assimilation.** Providers are optional
   replaceable substrates. Open formats and interoperable protocols are
   preferred over Xi-only compatibility requirements.
10. **Service without possession.** Sustainability, paid operations, or
    institutional participation never become permission to take private data,
    claim another creator's work, or erase a participant's right to decline.

## Acceptance gates

| Gate | Requirement | Current evidence |
| --- | --- | --- |
| TESSERA grammar | Native exact glyph packet round-trip and witness trace | ForgeCore v4.1 live receipts in established baseline |
| Sovereign adapter | Default deny; exact grants; no implicit fallback; separate continuation vs chat; no plaintext in receipts | 13/13 isolated tests; read-only Genesis checkpoint check; ephemeral loopback HTTP checks |
| Model migration | Xi-owned content-addressed path; matching GGUF checkpoint digest; no Ollama service mutation | Two verified Xi-vault hardlinks; physical inodes still shared |
| Native chat inference | Native worker executable, model weights loaded from Xi path, real request/response with Ollama unavailable | Not yet demonstrated |
| Restart and concurrent turns | Durable queue, cancellation, training admission, zero duplication and recovery | Canonical Tessera Gateway recovery artifact exists; this adapter has not integrated those guarantees |
| Federation | Separate voluntary nodes and participant-controlled authorization, no compelled central registry | Xi.Mesh and authenticated transport exist; universal external enrollment not demonstrated |
| Privacy | Backend-level proof for strict retention:none, not just gateway hashes | Genesis currently logs content; strict none refused |

## Implementation strategy

Keep Xi.Tessera Gateway as the control plane. Add native provider adapters, not
a new authority. Provide CPU-only backends for small and recovery work; GPU
work enters through existing cooperative admission. Keep the checkpoint
registry content-addressed with exact source/model license provenance.
Migrate one seat at a time after A/B checks, never from a tag alias alone.

This document intentionally does not grant any license to third-party weights
or silently change the Xi repository's publication/license policy.
