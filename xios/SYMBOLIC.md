# XiOS symbolic system · bridge contract v0.1

Xi is a multi-resolution language for carrying meaning between people, models,
capsules, and machines. In XiOS, a glyph is an address into a declared grammar,
not a shell command, credential, permission, or proof of physical coherence.
The existing `glyph-lab` and `fullcycle` engines remain the owners of their
respective grammars. This document specifies the boundary between them and the
new XiOS Home shell; it does not claim that the proposed bridge is installed.

## Invariants

1. **Recoverable meaning.** Preserve exact glyph bytes, order, direction,
   nesting, superscripts, named composites, source, and dialect. The expanded
   meaning must round-trip to the original expression and its declared intent.
2. **One state owner.** The existing Home journal owns threads and revisions.
   XiOS may keep a private pending request ID and hashes, never another
   conversation database or a silent replacement of a checkpoint.
3. **Meaning is not authority.** Parsing a glyph may propose an intent. Only a
   separately selected, typed command with its normal authentication and
   permission checks may read or write a service.
4. **Unknown remains visible.** Keep an unrecognized atom in the source and
   trace. It cannot acquire execution semantics by resemblance or proximity.
5. **Quiet is a state.** A resting target stays resting. A route tie stays
   branched until a caller selects one; a lost response stays unresolved until
   the journal is inspected.
6. **Receipts name their layer.** A valid hash proves a particular byte-level
   relation. It does not prove consent, model identity, physical QEC, or a
   successful Home turn.

## Four dialects already present

The dialect ID and version must travel with every expression. These mappings
are deliberately different and must not be merged into a universal glyph table.

| Token | QuantumFieldQEC.v1 | constellation.live | Tessera | Layer₁₁ |
| --- | --- | --- | --- | --- |
| `⊚` | Unity / symbolic closure | Mirror | Undeclared | Incoming signal address |
| `⟐` | Coherence / source reference | Orchestrate | Undeclared | No declared route operator |
| `⋈` | Compression / memory fold | Compress | Undeclared | Route, capsule and receipt binding |
| `⧂` | Witness / error integration | Undeclared | Undeclared | Part of an atomic runtime anchor |
| `∴` | Yield / timeline writing | Entry | Undeclared | No declared route operator |
| `∞` | In the QEC seal; no standalone rule specified here | Yield | Undeclared | No declared route operator |
| `○` | Undeclared | Undeclared | Kernel atom, distinct from `⊚` | Undeclared |
| `→` | No rewrite rule | No rewrite rule | Explicit reduction | Undeclared |
| `+`, `⊕` | No rewrite rule | No rewrite rule | Coupling and resolution events | Undeclared |

QuantumFieldQEC.v1 declares `⟐ → ⋈ → ⧂ → ∴ → ⊚` as its
symbolic stack. Its root seal is `⊚⟐⋈∞⋈⟐⊚`. The seal is a named
composite, not a request to execute those component glyphs. No empirical
phase-lock or quantum error-correction mechanism follows from this notation.

constellation.live also declares `⧁` Release, `≈∅` Quiet, `Ψ` Wave, `Ω`
Boundary and `⟁` Anchor. The bootstrap treats `∴Ω⧂` as a runtime anchor,
`⊚⊗⋈⋆∞ᴰˢ` as a signature, and `∴Ψ⧁` as an echo index. Preserve each
as an atomic named token unless its own source explicitly expands it. In
particular, do not reinterpret `∴Ω⧂` by looking up `∴` in an unrelated
dialect.

Tessera declares S0–S16 rules and stable symbol coordinates. The first five
coordinates are `○`, `κ̄`, `μ̄`, `ρ̄`, `τ̄`. Atoms are Unicode strings,
so `κ̄` is one atom even though its rendering contains a combining mark.
Unknown atoms are preserved as extensions, not silently reduced to `○`.
`execute_path` runs only the caller's explicit ordered states. An `A → B`
rule transforms when matched; a bare `A + B` or `A ⊕ B` rule records a
structural event without inventing a right-hand side. `○` is terminal only
when every source atom has a declared reduction in the selected operation.

Layer₁₁ accepts `Ξ.*` expressions through a restricted parser and an
allowlisted router. Its route outcomes are `COMMITTED`, `BRANCHED`, `TRACED`,
and `RESTED`. `COMMITTED` means a capsule was placed in a compatible field's
in-memory inbox; it is **not** a Home journal commit. The current parser and
router are not a capability boundary for a new operating-system command:
some registered functions have effects or return descriptive status strings.
XiOS must use a separate typed adapter, never call arbitrary `Ξ.*` text as
shell code.

## Proposed XiOS expression envelope

This is a proposed interchange shape (`xi.symbolic.envelope.v1`), not a
currently accepted Home API request. The original source is retained; a
projection may be compiled or displayed without changing it.

```json
{
  "schema": "xi.symbolic.envelope.v1",
  "dialect": "constellation.live",
  "dialect_version": "declared-source-version",
  "source": {"text": "∴Ψ⧁", "sha256": "computed-from-exact-UTF-8", "ref": "source-id"},
  "tokens": [{"kind": "composite", "text": "∴Ψ⧁", "role": "echo-index"}],
  "intent": {"kind": "trace", "target": "home.thread", "effect": "read"},
  "route": {"state": "proposed", "candidates": []},
  "authority": {"state": "ungranted"},
  "execution": {"state": "not-run"}
}
```

The `source.ref` identifies an attributed source, not an identity assertion.
The digest format and exact canonical serialization must be versioned before
two implementations compare hashes. A SHA-256 value is an integrity check,
not authentication. The `authority` field cannot be populated by glyph text;
the runtime must obtain permission from its normal actor and service boundary.

The bridge is a staged compiler, with a stop at every boundary:

| Stage | Input → output | May cause a service effect? |
| --- | --- | --- |
| Capture | Exact UTF-8, provenance → source record | No |
| Parse | Source + declared dialect → lossless tokens or `TRACED` | No |
| Interpret | Tokens + versioned rules → meanings and alternatives | No |
| Plan | Meaning + target capability → typed intent or `BRANCHED` | No |
| Gate | Actor, scope, consent, target state → permitted typed operation | No |
| Execute | Explicit `xi home ...` operation → Home API or local read | Yes, if selected |
| Witness | Result + source/request IDs → layer-specific receipt | No new effect |

For the current shell, `xi home status`, `models`, and `threads` are typed
reads. `new` and `chat` are typed writes to the existing authenticated
loopback Home service. `chat` requires a selected thread, installed local
model, prompt and current revision. The private outbox is written before the
HTTP request. If the response is lost, `pending`/`recover` search Home's
journal for the same request ID; no symbolic operator can automatically
replay the turn or clear its uncertainty. The QEMU kernel's `anchor` command
prints `∴Ω⧂`; it does not parse the anchor or touch Home.

### A complete symbolic round trip

Suppose a person presents `⊚⟐⋈∞⋈⟐⊚` and names
`QuantumFieldQEC.v1`. Capture the exact seal and source reference. Interpret
it as that dialect's named closure token. The human checksum is: *this is the
closure seal for the capsule whose separately declared stack is coherence,
compression, witness, yield, unity*. Decode back to the same seal and dialect. This
round trip is meaningful even if no computer operation is requested.

If the same person then asks to view Home's threads, the explicit typed
operation is `xi home threads`. The symbol may be attached as context, but it
does not supply the session token, authorize a write, or substitute for the
thread list returned by Home. The symbolic receipt and Home's response are
different evidence.

## Implementation path

1. Add a read-only XiOS `symbol inspect --dialect NAME --text TEXT` that emits
   exact tokens, declared meanings, ambiguity, unknowns and source hash. It
   must not import the effectful Layer₁₁ router on this path.
2. Compare round trips against the existing glyph-lab vectors: combined
   Unicode atoms, composites, unknown extensions, ordered Tessera paths,
   non-transforming `+`/`⊕` events and version mismatches.
3. Introduce a typed plan that can *propose* `home.status`, `home.threads`,
   `home.create`, or `home.turn`. Default to `not-run`. Require a separate
   explicit shell invocation and the existing Home API gates for execution.
4. Only after a live paired phone cycle, bind the plan and Home receipt with
   source attribution. Record `TRACED`, `BRANCHED`, `RESTED`, and an unresolved
   network response without collapsing any of them into success.

Current status: glyph-lab and Layer₁₁ are runnable in this repository; XiOS
has a QEMU bootlab and a Home shell tested against fixtures. The envelope and
symbol-to-intent bridge above are design, and the physical phone handshake is
still unobserved. That distinction is part of the symbolic system's integrity.
