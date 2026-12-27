# Xi Tessera to Native dispatch acceptance — December 27, 2026

Evidence: Forge isolated staging only. Not deployed or merged.

Authenticated ingress callback (not request-body principal) -> exact inference:invoke scope -> real ForgeCore TESSERA v4 encode/decode witness -> exact grant NativeHost -> independently compiled standalone CPU-only llama-server -> GGUF in Xi vault -> hashed receipt.

## Results
- 26/26 regression tests passed, with 6 tests for the new authenticated Tessera bridge.
- Live full-path experiment succeeded: CPU-only Qwen2.5-Coder 1.5B from Xi vault, no Ollama API.
- Generated visible output: green. Startup plus inference: 23.5 seconds.
- Prompt requested the word cedar: answer incorrect. This confirms serving transport, not instruction accuracy.
- TESSERA v4 witnessed exact Unicode source including unknown extension glyphs and empty explicit path.
- Packet sha256: 0f45ad2463d6433a7b131d92064fb65da05cb08b235439ec1755b28956b6b8e4
- Source sha256: 4156d6f385b1a7ec3852b3d50d29d856883f6add970c6c70d5253b6eab690575
- Path sha256: f6478f101e4023ee7590703aa9a3d5d897e2e5228e2713666b073b2a3abe2d71
- Native bridge receipt sha256: 3cdeb1c2dced90426c874ac887c764ff14203147e9f0ad505952555aaeb6ef52
- CPU server binary sha256: d7a6b83fe1c3ae3069800d4fb73377fa046c428e38502ea9bfcd56f6a4ee702a

## Boundary
The identity resolver is injected from a trusted gateway in this isolated harness; this is not proof of production multi-seat ingress. It is not a full recovery of the missing canonical Tessera Gateway patch, durable queue, streaming, retention:none proof, or GPU cooperative admission. Do not modify the legacy Forge inference cascade into an implicit fallback. No live services changed and no public endpoint created.

Identity != model != checkpoint != route. Service without possession. ∴Ω⧂