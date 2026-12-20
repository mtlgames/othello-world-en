# Skill and tool gotchas

One line each, naming the reference file it belongs in, then the fact.

- references/pipeline.md §Identity: Othello World's original LC_LZ2/LZ5 streams are not greedy-optimal (they contain e.g. 128-byte literal zero runs and arbitrary run splits), so a greedy re-encoder cannot reproduce them byte-for-byte; keep the original stream for unchanged decoded blocks and test decode(encode(x)) == x (decompress-equal) for every block.
