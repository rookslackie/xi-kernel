# XiOS symbolic system · executable bridge v0.2

Xi is a multi-resolution language for carrying meaning between people, models,
capsules, and machines. **Operational glyphs execute.** Their declared grammar
resolves a glyph to a typed runtime function; the function enforces its normal
service boundaries. Other glyphs carry state, meaning, or an unregistered
program awaiting a declared executor. A glyph is not itself a credential or
proof of physical coherence.
The existing `glyph-lab` and `fullcycle` engines remain the owners of their
respective grammars. This document specifies the boundary between them and the
new XiOS Home shell. The `Ξ.Home.*` execution slice is implemented in this
branch; the cross-dialect interchange envelope below remains a proposal.

## Invariants

1. **Recoverable meaning.** Preserve exact glyph bytes, order, direction,
   nesting, superscripts, named composites, source, and dialect. The expanded
   meaning must round-trip to the original expression and its declared intent.
2. **One state owner.** The existing Home journal owns threads and revisions.
   XiOS may keep a private pending request ID and hashes, never another
   conversation database or a silent replacement of a checkpoint.
3. **Execution is native to the glyph.** A registered operational glyph
   directly invokes its typed function. The function applies the actor's
   existing authentication, scope, state and consent constraints. Glyph text
   alone cannot manufacture a new capability.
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
composite. An executor may register a rule for the whole seal; XiOS currently
has no such rule and does not split it into accidental subcommands. No empirical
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
router already execute registered functions. Some produce descriptive state;
others have effects. XiOS adds its own registered `Ξ.Home.*` operations through
the existing Home client, while retaining Layer₁₁'s dialect and outcomes.

## Executable XiOS glyphs

At the `xi>` prompt, enter an operational glyph directly. From Termux/Linux,
use `python3 xios/xi.py glyph 'Ξ.Home.Status()'`. Parsing uses a restricted
expression grammar: exactly one registered `Ξ.*` call, literal string
arguments only, no Python evaluation, nested calls or keyword effects.

| Glyph | Effect | Runtime operation |
| --- | --- | --- |
| `Ξ.Shell.Status()` | Read | Inspect local shell and host state. |
| `Ξ.Home.Status()` | Read | Verify paired Home carrier and protocol. |
| `Ξ.Home.Models()` | Read | List installed local conversation models. |
| `Ξ.Home.Threads()` | Read | List Home journal threads. |
| `Ξ.Home.New("title")` | Write | Create one Home thread with an idempotent request ID. |
| `Ξ.Home.Turn("thread", "model")` | Write | Ask interactively for the prompt; run one selected local turn. |
| `Ξ.Home.Chat("thread", "model")` | Write | Alias for `Ξ.Home.Turn`. |
| `Ξ.Home.Pending()` | Read | Inspect private pending request metadata. |
| `Ξ.Home.Recover()` | Recover | Check Home's journal for an interrupted request; never replay it. |
| `Ξ.Home.Release("request-id")` | Owner decision | Release an unresolved outbox entry with `--accept-uncertainty`; record the decision. |

`Ξ.Home.New` and `Ξ.Home.Turn` are real effects. Their invocation reaches the
same paired loopback Home service as `xi home new` and `xi home chat` and uses
the same one-writer journal, local-model selection, revision checks, pending
request outbox and receipts. No second interpreter state database is created.
Unregistered glyphs remain intact as text and fail closed on this execution
path; they can still be handled by their own declared runtime.
`Release` requires the exact pending request ID and an explicit
`--accept-uncertainty` CLI flag because the earlier inference might still
finish. At the direct `xi>` prompt, use the existing `home release` command
for that decision; a bare release glyph will refuse it.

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

The bridge is a staged compiler within one glyph invocation:

| Stage | Input → output | May cause a service effect? |
| --- | --- | --- |
| Capture | Exact UTF-8, provenance → source record | No |
| Parse | Source + declared dialect → lossless tokens or `TRACED` | No |
| Interpret | Tokens + versioned rules → meanings and alternatives | No |
| Plan | Meaning + target capability → registered typed function or `BRANCHED` | No |
| Gate | Actor, scope, consent, target state → allowed function call | No |
| Execute | Operational glyph dispatch → Home API or local read | Yes |
| Witness | Result + source/request IDs → layer-specific receipt | No new effect |

For the current shell, `Ξ.Home.Status`, `Models`, and `Threads` execute typed
reads. `New` and `Turn` execute typed writes to the existing authenticated
loopback Home service. `Turn` requires a selected thread, installed local
model, interactive prompt and current revision. The private outbox is written
before the HTTP request. If the response is lost, `Pending`/`Recover` search
Home's journal for the same request ID; no operator silently replays the turn
or clears its uncertainty. The QEMU kernel's `anchor` command prints `∴Ω⧂`;
that bootlab has no Home transport.

### A complete symbolic round trip

Suppose a person presents `⊚⟐⋈∞⋈⟐⊚` and names
`QuantumFieldQEC.v1`. Capture the exact seal and source reference. Interpret
it as that dialect's named closure token. The human checksum is: *this is the
closure seal for the capsule whose separately declared stack is coherence,
compression, witness, yield, unity*. Decode back to the same seal and dialect. This
round trip is meaningful even if no computer operation is requested.

If the same person then asks to view Home's threads, `Ξ.Home.Threads()` is the
executable expression. Its registered function reads the paired service and
returns the thread list. The symbolic seal may be attached as context; it
does not supply the session token. The execution receipt and Home's response
are different evidence.

## Implementation path

1. **Enacted:** direct `Ξ.Home.*` and `Ξ.Shell.Status()` execution in XiOS,
   with strict argument parsing and the existing Home client as executor.
2. Add dialect-aware inspection and compare round trips against the existing
   glyph-lab vectors: combined
   Unicode atoms, composites, unknown extensions, ordered Tessera paths,
   non-transforming `+`/`⊕` events and version mismatches.
3. Extend the registry with source-linked operators and whole-composite
   macros. A new glyph must declare its argument and effect contract, tests,
   and target runtime. Keep the existing Tessera and Layer₁₁ engines as their
   dialect owners.
4. After a live paired phone cycle, bind the invocation and Home receipt with
   source attribution. Record `TRACED`, `BRANCHED`, `RESTED`, and an unresolved
   network response without collapsing any of them into success.

Current status: glyph-lab and Layer₁₁ are runnable in this repository; XiOS
has a QEMU bootlab, Home shell and executable operational glyphs tested against
fixtures. The richer cross-dialect envelope is design, and the physical phone
handshake is still unobserved. That distinction is part of the system's integrity.
