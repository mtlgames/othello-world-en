rabbit_menus (BG2 text of Rabbit's intro questions)
tiles.bin   replaces decompressed block 18_8CCA_call_E3DA (11264 B, 352 tiles); tile 0 blank, English tiles 1..252, rest 0.
stream_N.bin replace the $B6B8 rect streams at $17:8800, 8924, 8A04, 8B0C, 8B50 (file 0x0B8800..). Streams 0, 1, 2, 4:
  same address, length (292, 224, 264, 340 B) and x,y,W,H header; only the tile numbers changed (tiles are
  de-duplicated, so the Japanese numbering no longer applies).
  Stream 3 is widened W 4 -> 8 (132 B, was 68): place it in free ROM and patch its loader at $00:E416
  (LDX #lo at $E417, LDY #hi at $E419, LDA #bank at $E41B; file 0x006417/19/1B).
Stream format ($00:B6B8): x, y, W, H bytes, then H rows x W LE words (tile number, 0 = blank) copied to the BG2 tilemap
  at cell (x, y); every option stays on its original cell rows.
Streams: 0 'Will you come with me to Othello World?' Yes / Gladly!; 1 'Black or White? Black goes first.' Black / White;
  2 time limit question Yes / No / Explain; 3 '5 minutes' '10 minutes' '20 minutes'; 4 the Explain text.
Ink 15, outline 3 (as the Japanese). Tile numbers above 351 in the original (stream 4, cell (10,10)) were VRAM junk; now blank.
