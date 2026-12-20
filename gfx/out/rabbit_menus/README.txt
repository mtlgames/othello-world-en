rabbit_menus (BG2 text of Rabbit's intro questions)
tiles.bin   replaces decompressed block 18_8CCA_call_E3DA (11264 B, 352 tiles); tile 0 blank, English tiles 1..242, rest 0.
stream_N.bin replace the $B6B8 rect streams at $17:8800, 8924, 8A04, 8B0C, 8B50 (file 0x0B8800..), same address, same
  length (292, 224, 264, 68, 340 B), same x,y,W,H header: only the tile numbers changed (tiles are de-duplicated, so the
  Japanese numbering no longer applies).
Stream format ($00:B6B8): x, y, W, H bytes, then H rows x W LE words (tile number, 0 = blank) copied to the BG2 tilemap
  at cell (x, y); every option stays on its original cell rows.
Streams: 0 'Will you come with me to Othello World?' Yes / Gladly!; 1 Play Black?/Play White? + two-line caps options;
  2 time limit question Yes / No / Explain; 3 '5 min' '10 min' '20 min'; 4 the Explain text.
Ink 15, outline 3 (as the Japanese). Tile numbers above 351 in the original (stream 4, cell (10,10)) were VRAM junk; now blank.
