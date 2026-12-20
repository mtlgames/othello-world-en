# Skill and tool gotchas

One line each, naming the reference file it belongs in, then the fact.

- references/pipeline.md §Identity: Othello World's original LC_LZ2/LZ5 streams are not greedy-optimal (they contain e.g. 128-byte literal zero runs and arbitrary run splits), so a greedy re-encoder cannot reproduce them byte-for-byte; keep the original stream for unchanged decoded blocks and test decode(encode(x)) == x (decompress-equal) for every block.
- references/platform-snes.md §Assemblers: asar 1.91 assembles `LDA #($7EE800>>16)` as a 16-bit immediate (`A9 7E 00`) even after `SEP #$20` because the expression references a 24-bit constant; force `LDA.b` on 8-bit immediates derived from 24-bit expressions.
- scripts/review_agent.py: supports only claude/codex/opencode; an `antigravity:<model>` review agent needs the `agy` CLI (`agy --mode plan --model gemini-4-neon-high -p="<prompt>"`; `-p` takes the prompt as an attached value, not stdin). Wrapped in tools/review.py.
- assets/batches.py: entry_key returns id@addr whenever an entry has "addr", and split() writes jp raw into the TSV, so a script JSON with real newlines in jp breaks the batch TSV; adapter must escape newlines on load/write.
- references/pipeline.md §Checks: asar 1.91 fails with a ROM-title error when assembling onto an all-00/all-FF image to derive ASM allowed ranges for `romdiff.py`; pass `--no-title-check`.
- references/platform-snes.md §Assemblers: asar 1.91 assembles `BRA $DA9F` (numeric target address) as raw byte `$80 $9F` instead of computing a PC-relative branch offset; use a label or explicit `db $80, <disp>`.
- emulator-qa.md: a warp into opponent select looks fine but starting a match from that state returns to title (no real caller); verify match start through the real password route.
