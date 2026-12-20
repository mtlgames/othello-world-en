credits: ending staff credits (BG2).
tiles.bin  replaces decompressed block 01_ADB8_call_D404 (14336 B, same length): 6 new letter tiles (B Y F J W Z) in tile slots that nothing referenced, JP name kanji tiles blanked.
map.bin    replaces the tilemap at $1B:B600 (file 0x0DB600, 132 rows x 32 words = 8448 B; the brief's 0x0DC600 is 0x1000 too high).
Each name = one line of 8 px serif caps, one tile per letter (map entries of the game's own header letters, palette 5),
in the top tile row of the Japanese strip; the strip's two tile rows were cleared first. Start column 17 (the headers'),
or 31 - length for names over 14 characters (column 31 stays empty). Names: see gfx/credits.tsv (readings marked unsure there).
Row, start column, length: [(4, 17, 13), (10, 14, 17), (16, 17, 13), (18, 17, 8), (20, 16, 15), (22, 17, 11), (30, 17, 12), (38, 17, 12), (44, 17, 13), (46, 16, 15), (52, 14, 17), (54, 16, 15), (60, 17, 10), (68, 17, 13), (70, 17, 12), (72, 16, 15), (79, 13, 18), (81, 17, 12), (83, 17, 14), (85, 17, 12), (87, 17, 12), (89, 17, 14), (91, 14, 17), (98, 17, 13)]
