; Othello World (SNES, LoROM) — Proportional 16x16 Sprite-Strip VWF Engine
; Assembled with asar v1.91 (--fix-checksum=off) onto 2 MiB expanded ROM.
;
; Architecture:
;   Instead of 1 character per 16x16 sprite (which hits the SNES 34-tile/scanline
;   limit at 17 chars and the 47-sprite pool on multi-line English screens), this
;   engine composites proportional 3-color ({0, 3, 15}) English glyphs pixel-by-pixel
;   into 16x16 4bpp sprite tiles in WRAM ($7E:E800 top / $7E:EA00 bot, exact +$0200
;   stride for the game's unmodified NMI DMA channel 2 at $00:8573).
;   Each sprite pool slot X (0..$2E) maps 1-to-1 to VRAM 16x16 tile slot X ($7000+),
;   eliminating cache eviction bugs while keeping $00:B9F8 (clear rect) and $00:BA3D
;   (clear all) working natively. Native 4bpp icons ({A}, {B}, {tear}, note, heart, {X})
;   are DMA'd directly from Bank $20 with full 16-color shading.

asar 1.90
lorom

; ---- WRAM state inside replaced glyph cache ($0A1A..$0A93, verified unused elsewhere) ----
!VWF_ACTIVE = $0A1A     ; 1B: 1 if an active VWF tile is open
!VWF_SLOT   = $0A1B     ; 1B: current sprite pool slot (0..$2E)
!VWF_X0     = $0A1C     ; 1B: current tile left X pixel
!VWF_Y      = $0A1D     ; 1B: current tile Y pixel
!VWF_NEXT_X = $0A1E     ; 1B: expected $C3 for contiguous continuation
!VWF_BITX   = $0A1F     ; 1B: current pixel X offset inside current tile (0..15)
!VWF_PAL    = $0A20     ; 1B: current tile palette ($C1)
!VWF_PRI    = $0A21     ; 1B: current tile priority ($C2)
!VWF_BATCH  = $0A22     ; 1B: 1 during instant $B9CB/$B9EA (no typewriter callback)
!VWF_DIRTY  = $0A23     ; 1B: 1 if current tile has un-flushed pixels
!VWF_ADV    = $0A24     ; 1B: effective advance width of current glyph
!VWF_SHIFT  = $0A25     ; 1B: right-shift count (0..7)
!VWF_HI8    = $0A26     ; 1B: 1 if bitx >= 8
!VWF_ROW    = $0A27     ; 1B: current row (0..15)
!VWF_GOFF   = $0A28     ; 2B: offset into $20:8000 for current glyph row
!VWF_CUR    = $0A2A     ; 2B: shifted 16-bit row word for current tile
!VWF_SPILL  = $0A2C     ; 2B: shifted 16-bit row word for spill tile
!VWF_SPILLF = $0A2E     ; 1B: nonzero if any pixel spilled into next tile
!VWF_CODE   = $0A2F     ; 1B: current character code
!VWF_VRAM   = $0A30     ; 2B: VRAM word address ($7000+) for current slot
!VWF_TILE   = $0A32     ; 2B: OAM tile index (low byte used; 2B safe for 16-bit write)
!VWF_DSTOFF = $0A34     ; 2B: buffer offset ($0000..$000E top, $0200..$020E bot)

; ---- WRAM 16x16 4bpp tile buffers ($7E:E800..$7E:EB3F, verified 0 writes in orig ROM) ----
!VWF_CUR_TOP   = $7EE800
!VWF_SPILL_TOP = $7EE900
!VWF_CUR_BOT   = $7EEA00  ; exact +$0200 from VWF_CUR_TOP for NMI DMA $00:8573
!VWF_SPILL_BOT = $7EEB00  ; exact +$0200 from VWF_SPILL_TOP

; ---- Bank $20 font asset addresses ----
!FONT_2BPP     = $208000  ; 129 x 64 B = $2040 B ($20:8000..$20:A03F)
!FONT_WIDTHS   = $20A040  ; 256 B ($20:A040..$20:A13F)
!FONT_ICON_IDX = $20A140  ; 256 B ($20:A140..$20:A23F)
!FONT_ICONS    = $20A240  ; $0380 B ($20:A240..$20:A5BF), +$0200 stride top/bot
!UI_BANK       = $28      ; Relocated Bank $00 UI strings + password strings

; =============================================================================
; Bank $00 hooks (all verified free of internal branch targets)
; =============================================================================

; Expand ROM header size byte: 1 MiB ($0A) -> 2 MiB ($0B)
org $00FFD7
    db $0B

; Hook $00:B96F (draw single char in A at ($C3, $C4)); original is $B96F..$B982 (20 B)
org $00B96F
    JSL vwf_draw_char
    RTS
call_9a66:          ; $00:B974 — Bank $00 trampoline to OAM allocator $00:9A66
    JSR $9A66
    RTL
call_cb_cd:         ; $00:B978 — Bank $00 trampoline to per-char callback ($00CD,x)
    LDX #$00
    JSR ($00CD,x)
    RTL
    NOP : NOP : NOP : NOP : NOP
assert pc() <= $00B983

; Hook $00:B9CB (draw NUL-terminated string at [$C5]); original is $B9CB..$B9E9 (31 B)
org $00B9CB
    JSL vwf_draw_str
    RTS
    fillbyte $EA : fill 26
assert pc() <= $00B9EA

; Hook $00:B9EA (read X,Y then draw NUL string at [$C5]); original is $B9EA..$B9F7 (14 B)
org $00B9EA
    JSL vwf_draw_xystr
    RTS
    fillbyte $EA : fill 9
assert pc() <= $00B9F8

; Hook $00:B9F8 (clear sprites in rect C9..CA, CB..CC); original is $B9F8..$BA3C (69 B)
org $00B9F8
    JSL vwf_clear_rect
    RTS
    fillbyte $EA : fill 64
assert pc() <= $00BA3D

; Hook $00:D941 (password check against 6 pointers at $00:DE83, strings in Bank $28)
; Original is $D941..$D973 (51 B)
org $00D941
    JSL vwf_check_password
    RTS
    fillbyte $EA : fill 46
assert pc() <= $00D974

; Halve typewriter delays for English (~2x characters vs Japanese) so timed screens
; (setup menus $C7F0, password reveal & world-clear rabbit $EA8B) pace naturally.
org $00C7F1
    db $02              ; was $04 frames/char
org $00EA8C
    db $04              ; was $08 frames/char

; Center player name ($0B3F) in the 48-px HUD nameplate (X=198..246)
; Original $00:8979..$00:897C: LDA #$C6 (A9 C6); STA $C3 (85 C3).
org $008979
    JSL vwf_center_hud_name
assert pc() == $00897D

; Center player name ($0B3F) on match WIN banner (board inner X=40..135, center=88, $C8=+8)
; Original $00:8F80..$00:8F8C: loop measuring $0B3F length + LDA $8D0B,x; STA $C3 (13 B).
org $008F80
    JSL vwf_center_win_name
    fillbyte $EA : fill 9
assert pc() == $008F8D

; Copy 2-Player White name ("ALICE\0") from Bank $28 pointer at $00:97CB into $0B3F..$0B44
; Original $00:95B9..$00:95C3: LDX #$03; LDA $97CB,x; STA $0B3F,x; DEX; BPL $95BB (11 B).
org $0095B9
    JSL vwf_copy_2p_name
    fillbyte $EA : fill 7
assert pc() == $0095C4

; Center player name ($0B3F) on password reveal screen (inner frame X=72..175, center=124)
; Original $00:EAD3..$00:EAD7: LDA $EAE8,x (BD E8 EA); STA $C3 (85 C3) (5 B).
org $00EAD3
    JSL vwf_center_pw_name
    NOP
assert pc() == $00EAD8

; Default name/password entry keyboard to English page ($D7 = 2; docs/decisions.md D10, D12).
; Original $00:DBC2..$00:DBC7: STZ $D7 (64 D7); JSR $DBC8 (20 C8 DB); RTS (60).
; Falls straight through into $00:DBC8 (sets BG3 H-scroll from $DDE2[$D7*2] and returns).
org $00DBC2
    LDA #$02
    STA $D7
    NOP
    NOP
assert pc() == $00DBC8

; Lock keyboard to English page ($D7 = 2): bypass SELECT page-cycle ($00:DA86..$00:DA9E, D12).
; Original $00:DA8A: F0 13 (BEQ $DA9F). Replaced with BRA $DA9F (80 13).
; Note: in asar v1.91, `BRA $DA9F` emits raw `$9F` instead of a PC-relative offset, so emit bytes directly.
org $00DA8A
    db $80, $13         ; BRA $DA9F
assert pc() == $00DA8C

; =============================================================================
; Bank $20: Font Data & VWF Engine Code
; =============================================================================

org $208000
    incbin "vwf_2bpp.bin"
assert pc() <= $20A040

org $20A040
    incbin "vwf_widths.bin"
assert pc() <= $20A140

org $20A140
    incbin "vwf_icon_idx.bin"
assert pc() <= $20A240

org $20A240
    incbin "vwf_icons.bin"
assert pc() <= $20A5C0

org $20A600

; -----------------------------------------------------------------------------
; vwf_draw_xystr: Entry for $00:B9EA (reads X, Y from [$C5], then draws string)
; Entry: M=8, X=8
; -----------------------------------------------------------------------------
vwf_draw_xystr:
    LDY #$00
    LDA [$C5],y
    STA $C3
    INY
    LDA [$C5],y
    STA $C4
    INY
    BRA vwf_draw_str_from_y

; -----------------------------------------------------------------------------
; vwf_draw_str: Entry for $00:B9CB (draws NUL-terminated string at [$C5])
; Entry: M=8, X=8. Advances 16-bit $C5/$C6 past NUL (matches original).
; -----------------------------------------------------------------------------
vwf_draw_str:
    LDY #$00

vwf_draw_str_from_y:
    ; Enable batch mode if callback ($CD/$CE) == $B9CA (instant draw, no typewriter)
    STZ !VWF_BATCH
    LDA $CD
    CMP #$CA
    BNE .loop
    LDA $CE
    CMP #$B9
    BNE .loop
    LDA #$01
    STA !VWF_BATCH

.loop:
    LDA [$C5],y
    BEQ .done
    PHY
    JSL vwf_draw_char
    LDA !VWF_BATCH
    BNE .skip_cb
    JSL call_cb_cd
.skip_cb:
    PLY
    INY
    BRA .loop

.done:
    ; Flush any pending partial VWF tile at end of string
    LDA !VWF_ACTIVE
    BEQ .no_flush
    LDA !VWF_DIRTY
    BEQ .no_flush
    PHY
    JSR vwf_flush_cur
    PLY
.no_flush:
    STZ !VWF_BATCH
    INY
    TYA
    CLC
    ADC $C5
    STA $C5
    BCC .no_inc
    INC $C6
.no_inc:
    RTL

; -----------------------------------------------------------------------------
; vwf_clear_rect: Entry for $00:B9F8
; Clears all sprite slots in ($C9..$CA, $CB..$CC) and resets active VWF run.
; Entry: M=8, X=8
; -----------------------------------------------------------------------------
vwf_clear_rect:
    STZ !VWF_ACTIVE
    STZ !VWF_DIRTY
    LDX #$00
.loop:
    LDA $0A94,x
    BEQ .next
    LDA $0AC3,x
    CMP $C9
    BCC .next
    LDA $CA
    CMP $0AC3,x
    BCC .next
    LDA $0AF2,x
    CMP $CB
    BCC .next
    LDA $CC
    CMP $0AF2,x
    BCC .next
    ; Hide OAM sprite X+1 (X=1, Xhi=1 -> off-screen)
    LDA #$01
    STA $4E
    STA $4F
    TXA
    CLC
    ADC #$01
    PHX
    JSL call_9a66
    PLX
    STZ $0A94,x
.next:
    INX
    CPX #$2F
    BNE .loop
    RTL

; -----------------------------------------------------------------------------
; vwf_draw_char: Entry for $00:B96F
; Input: A = char code ($01..$FF), M=8, X=8. Preserves X and Y.
; -----------------------------------------------------------------------------
vwf_draw_char:
    PHX
    PHY
    STA $BC
    STA !VWF_CODE

    ; Compute effective advance = widths[code] + max(0, $C8)
    ; Negative $C8 ($FE/-2, $FF/-1) was for wide Japanese kana; ignore it for proportional English.
    TAX
    LDA.l !FONT_WIDTHS,x
    LDY $C8
    BMI .no_extra
    CLC
    ADC $C8
.no_extra:
    STA !VWF_ADV

    ; --- Case 1: Space ($80) ---
    LDA !VWF_CODE
    CMP #$80
    BNE .not_space

    LDA !VWF_ACTIVE
    BEQ .space_advance_only
    ; Check continuation: same Y, same pal/pri, $C3 == VWF_NEXT_X
    LDA $C4
    CMP !VWF_Y
    BNE .space_break
    LDA $C3
    CMP !VWF_NEXT_X
    BNE .space_break
    LDA $C1
    CMP !VWF_PAL
    BNE .space_break
    LDA $C2
    CMP !VWF_PRI
    BNE .space_break

    ; Contiguous space inside current tile
    LDA $C3
    CLC
    ADC !VWF_ADV
    STA $C3
    STA !VWF_NEXT_X
    LDA !VWF_BITX
    CLC
    ADC !VWF_ADV
    CMP #$10
    BCS .space_break_after_adv
    STA !VWF_BITX
    JMP .ret

.space_break_after_adv:
    LDA !VWF_DIRTY
    BEQ .space_clr
    JSR vwf_flush_cur
.space_clr:
    STZ !VWF_ACTIVE
    JMP .ret

.space_break:
    LDA !VWF_DIRTY
    BEQ .space_clr2
    JSR vwf_flush_cur
.space_clr2:
    STZ !VWF_ACTIVE
.space_advance_only:
    LDA $C3
    CLC
    ADC !VWF_ADV
    STA $C3
    JMP .ret

    ; --- Case 2: Native 4bpp multi-color icon ({A}, {B}, {tear}, note, heart, {X}) ---
.not_space:
    TAX
    LDA.l !FONT_ICON_IDX,x
    BNE .is_icon
    JMP .normal_vwf
.is_icon:

    ; Flush any open VWF tile first
    PHA
    LDA !VWF_ACTIVE
    BEQ .icon_no_flush
    LDA !VWF_DIRTY
    BEQ .icon_no_flush
    JSR vwf_flush_cur
.icon_no_flush:
    STZ !VWF_ACTIVE
    STZ !VWF_DIRTY
    PLA
    DEC A               ; icon slot 0..5
    PHA

    JSR vwf_alloc_slot  ; returns X = slot, Carry clear on success
    BCC .icon_got_slot
    PLA
    JMP .advance_only

.icon_got_slot:
    LDA !VWF_CODE
    STA $0A94,x
    LDA $C3
    STA $0AC3,x
    LDA $C4
    STA $0AF2,x
    JSR vwf_calc_vram   ; sets !VWF_TILE and !VWF_VRAM from X

    ; Wait for previous DMA channel 2
.icon_wait:
    LDA $44
    BNE .icon_wait

    ; Set VRAM dest ($47/$48) and ROM source ($49/$4A/$4B = !FONT_ICONS + icon_slot*64)
    PLA                 ; icon slot 0..5
    PHX                 ; save sprite pool slot
    REP #$20
    AND #$00FF
    ASL A : ASL A : ASL A : ASL A : ASL A : ASL A  ; * 64
    CLC
    ADC.w #(!FONT_ICONS&$FFFF)
    STA $49
    LDA !VWF_VRAM
    STA $47
    SEP #$20
    LDA.b #(!FONT_ICONS>>16)
    STA $4B
    LDA #$01
    STA $44

    ; Place OAM sprite X+1
    PLX
    LDA $C3
    STA $4E
    STZ $4F
    LDA $C4
    STA $50
    LDA !VWF_TILE
    STA $51
    LDA #$01
    STA $52
    LDA $C1
    STA $53
    LDA $C2
    STA $54
    STZ $55
    STZ $56
    TXA
    INC A
    JSL call_9a66
    JMP .advance_only

    ; --- Case 3: Proportional 2-plane VWF glyph ---
.normal_vwf:
    ; Clamp codes >= $80 to '#' ($2A) debug fallback
    LDA !VWF_CODE
    CMP #$80
    BCC .code_ok
    LDA #$2A
    STA !VWF_CODE
.code_ok:

    ; Check if we continue the currently open VWF tile
    LDA !VWF_ACTIVE
    BEQ .start_new_tile
    LDA $C4
    CMP !VWF_Y
    BNE .flush_and_new
    LDA $C3
    CMP !VWF_NEXT_X
    BNE .flush_and_new
    LDA $C1
    CMP !VWF_PAL
    BNE .flush_and_new
    LDA $C2
    CMP !VWF_PRI
    BNE .flush_and_new
    ; Continuing same tile: ensure any previous DMA from CUR finished before modifying CUR
.wait_cur:
    LDA $44
    BNE .wait_cur
    BRA .ready_to_blit

.flush_and_new:
    LDA !VWF_DIRTY
    BEQ .start_new_tile
    JSR vwf_flush_cur

.start_new_tile:
    STZ !VWF_ACTIVE
    STZ !VWF_DIRTY
    JSR vwf_alloc_slot
    BCC .got_new_slot
    JMP .advance_only
.got_new_slot:
    LDA #$01
    STA $0A94,x
    LDA $C3
    STA $0AC3,x
    STA !VWF_X0
    LDA $C4
    STA $0AF2,x
    STA !VWF_Y
    STX !VWF_SLOT
    LDA $C1
    STA !VWF_PAL
    LDA $C2
    STA !VWF_PRI
    STZ !VWF_BITX
    LDA #$01
    STA !VWF_ACTIVE
    JSR vwf_calc_vram
.wait_new:
    LDA $44
    BNE .wait_new
    JSR vwf_clear_cur

.ready_to_blit:
    JSR vwf_clear_spill
    JSR vwf_blit_glyph
    LDA #$01
    STA !VWF_DIRTY

    ; Advance X cursor & bitx
    LDA $C3
    CLC
    ADC !VWF_ADV
    STA $C3
    STA !VWF_NEXT_X

    LDA !VWF_BITX
    CLC
    ADC !VWF_ADV
    CMP #$10
    BCC .stay_in_tile

    ; Crossed 16-pixel boundary: flush completed tile!
    SEC
    SBC #$10
    PHA                     ; save new bitx (0..15)
    JSR vwf_flush_cur

    LDA !VWF_X0
    CLC
    ADC #$10
    STA !VWF_X0

    ; Did any pixel actually spill into the next tile?
    LDA !VWF_SPILLF
    BEQ .no_spill_pixels

    ; Allocate a new sprite slot for the spilled pixels
    JSR vwf_alloc_slot
    BCC .spill_got_slot
    PLA
    STZ !VWF_ACTIVE
    BRA .ret

.spill_got_slot:
    LDA #$01
    STA $0A94,x
    LDA !VWF_X0
    STA $0AC3,x
    LDA !VWF_Y
    STA $0AF2,x
    STX !VWF_SLOT
    JSR vwf_calc_vram
.wait_spill:
    LDA $44
    BNE .wait_spill
    JSR vwf_copy_spill_to_cur
    PLA
    STA !VWF_BITX
    LDA #$01
    STA !VWF_DIRTY
    LDA !VWF_BATCH
    BNE .ret
    JSR vwf_flush_cur
    BRA .ret

.no_spill_pixels:
    PLA
    STZ !VWF_ACTIVE
    BRA .ret

.stay_in_tile:
    STA !VWF_BITX
    LDA !VWF_BATCH
    BNE .ret
    JSR vwf_flush_cur
    BRA .ret

.advance_only:
    LDA $C3
    CLC
    ADC !VWF_ADV
    STA $C3

.ret:
    PLY
    PLX
    RTL

; -----------------------------------------------------------------------------
; Helper: vwf_alloc_slot — find free slot X in 0..$2E ($0A94,x == 0).
; Returns Carry clear + X = slot, or Carry set if pool full. (M=8, X=8)
; -----------------------------------------------------------------------------
vwf_alloc_slot:
    LDX #$00
.loop:
    LDA $0A94,x
    BEQ .found
    INX
    CPX #$2F
    BNE .loop
    SEC
    RTS
.found:
    CLC
    RTS

; -----------------------------------------------------------------------------
; Helper: vwf_calc_vram — compute !VWF_TILE and !VWF_VRAM from slot X (0..$2E).
; Matches original $00:B8C6..$00:B8E7 exactly. Preserves X. (M=8, X=8)
; -----------------------------------------------------------------------------
vwf_calc_vram:
    TXA
    REP #$20
    AND #$00F8
    ASL A : ASL A
    STA $D5
    TXA
    AND #$0007
    ASL A
    ORA $D5
    STA !VWF_TILE
    ASL A : ASL A : ASL A : ASL A
    CLC
    ADC #$7000
    STA !VWF_VRAM
    SEP #$20
    RTS

; -----------------------------------------------------------------------------
; Helper: vwf_flush_cur — DMA !VWF_CUR_TOP/$EA00 to VRAM and update OAM sprite.
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_flush_cur:
.wait:
    LDA $44
    BNE .wait
    REP #$20
    LDA !VWF_VRAM
    STA $47
    LDA.w #(!VWF_CUR_TOP&$FFFF)
    STA $49
    SEP #$20
    LDA.b #(!VWF_CUR_TOP>>16)
    STA $4B
    LDA #$01
    STA $44

    LDA !VWF_X0
    STA $4E
    STZ $4F
    LDA !VWF_Y
    STA $50
    LDA !VWF_TILE
    STA $51
    LDA #$01
    STA $52
    LDA !VWF_PAL
    STA $53
    LDA !VWF_PRI
    STA $54
    STZ $55
    STZ $56
    LDA !VWF_SLOT
    INC A
    JSL call_9a66
    STZ !VWF_DIRTY
    RTS

; -----------------------------------------------------------------------------
; Helpers: clear CUR, clear SPILL, copy SPILL -> CUR (64B top + 64B bot).
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_clear_cur:
    REP #$20
    LDX #$3E
    LDA #$0000
.loop:
    STA.l !VWF_CUR_TOP,x
    STA.l !VWF_CUR_BOT,x
    DEX : DEX
    BPL .loop
    SEP #$20
    RTS

vwf_clear_spill:
    REP #$20
    LDX #$3E
    LDA #$0000
.loop:
    STA.l !VWF_SPILL_TOP,x
    STA.l !VWF_SPILL_BOT,x
    DEX : DEX
    BPL .loop
    SEP #$20
    STZ !VWF_SPILLF
    RTS

vwf_copy_spill_to_cur:
    REP #$20
    LDX #$3E
.loop:
    LDA.l !VWF_SPILL_TOP,x
    STA.l !VWF_CUR_TOP,x
    LDA.l !VWF_SPILL_BOT,x
    STA.l !VWF_CUR_BOT,x
    DEX : DEX
    BPL .loop
    SEP #$20
    RTS

; -----------------------------------------------------------------------------
; Helper: vwf_shift_word — shift 16-bit word in A right by !VWF_BITX (0..15)
; into !VWF_CUR (low 16 px) and !VWF_SPILL (next 16 px).
; Entry/Exit: M=16, X=8
; -----------------------------------------------------------------------------
vwf_shift_word:
    STZ !VWF_SPILL
    LDY !VWF_HI8
    BEQ .no_hi8
    XBA
    PHA
    AND #$FF00
    STA !VWF_SPILL
    PLA
    AND #$00FF
.no_hi8:
    STA !VWF_CUR
    LDY !VWF_SHIFT
    BEQ .done_shift
.sh_loop:
    LSR !VWF_CUR
    ROR !VWF_SPILL
    DEY
    BNE .sh_loop
.done_shift:
    LDA !VWF_SPILL
    BEQ .no_spill
    SEP #$20
    LDA #$01
    STA !VWF_SPILLF
    REP #$20
.no_spill:
    RTS

; -----------------------------------------------------------------------------
; Helper: vwf_blit_glyph — composite 16x16 2-plane glyph !VWF_CODE at !VWF_BITX
; into CUR ($7E:E800/$EA00) and SPILL ($7E:E900/$EB00).
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_blit_glyph:
    ; Compute HI8 (bit 3 of bitx) and SHIFT (bitx & 7)
    LDA !VWF_BITX
    AND #$07
    STA !VWF_SHIFT
    LDA !VWF_BITX
    LSR A : LSR A : LSR A
    AND #$01
    STA !VWF_HI8

    ; Compute glyph offset = code * 64
    REP #$20
    LDA !VWF_CODE
    AND #$00FF
    ASL A : ASL A : ASL A : ASL A : ASL A : ASL A
    STA !VWF_GOFF
    SEP #$20

    STZ !VWF_ROW
    STZ !VWF_DSTOFF
    STZ !VWF_DSTOFF+1

.row_loop:
    ; Load 16-bit mask word from !FONT_2BPP + !VWF_GOFF
    REP #$30                ; M=16, X=16
    LDX !VWF_GOFF
    LDA.l !FONT_2BPP,x
    BNE .has_mask
    ; Empty mask row -> skip both mask and fg
    BRL .next_row_16

.has_mask:
    SEP #$10                ; M=16, X=8 for vwf_shift_word
    JSR vwf_shift_word

    ; Write mask into p0/p1 of left (+0) and right (+32) 8x8 tiles
    SEP #$20                ; M=8
    REP #$10                ; X=16
    LDX !VWF_DSTOFF

    LDA !VWF_CUR+1
    BEQ .m_no_cl
    ORA.l !VWF_CUR_TOP,x
    STA.l !VWF_CUR_TOP,x
    STA.l !VWF_CUR_TOP+1,x
.m_no_cl:
    LDA !VWF_CUR
    BEQ .m_no_cr
    ORA.l !VWF_CUR_TOP+32,x
    STA.l !VWF_CUR_TOP+32,x
    STA.l !VWF_CUR_TOP+33,x
.m_no_cr:
    LDA !VWF_SPILL+1
    BEQ .m_no_sl
    ORA.l !VWF_SPILL_TOP,x
    STA.l !VWF_SPILL_TOP,x
    STA.l !VWF_SPILL_TOP+1,x
.m_no_sl:
    LDA !VWF_SPILL
    BEQ .m_no_sr
    ORA.l !VWF_SPILL_TOP+32,x
    STA.l !VWF_SPILL_TOP+32,x
    STA.l !VWF_SPILL_TOP+33,x
.m_no_sr:

    ; Now load 16-bit fg word from !FONT_2BPP + !VWF_GOFF + 2
    REP #$20                ; M=16, X=16
    LDX !VWF_GOFF
    LDA.l !FONT_2BPP+2,x
    BEQ .next_row_16

    SEP #$10                ; M=16, X=8
    JSR vwf_shift_word

    ; Write fg into p2/p3 of left (+16) and right (+48) 8x8 tiles
    SEP #$20                ; M=8
    REP #$10                ; X=16
    LDX !VWF_DSTOFF

    LDA !VWF_CUR+1
    BEQ .f_no_cl
    ORA.l !VWF_CUR_TOP+16,x
    STA.l !VWF_CUR_TOP+16,x
    STA.l !VWF_CUR_TOP+17,x
.f_no_cl:
    LDA !VWF_CUR
    BEQ .f_no_cr
    ORA.l !VWF_CUR_TOP+48,x
    STA.l !VWF_CUR_TOP+48,x
    STA.l !VWF_CUR_TOP+49,x
.f_no_cr:
    LDA !VWF_SPILL+1
    BEQ .f_no_sl
    ORA.l !VWF_SPILL_TOP+16,x
    STA.l !VWF_SPILL_TOP+16,x
    STA.l !VWF_SPILL_TOP+17,x
.f_no_sl:
    LDA !VWF_SPILL
    BEQ .f_no_sr
    ORA.l !VWF_SPILL_TOP+48,x
    STA.l !VWF_SPILL_TOP+48,x
    STA.l !VWF_SPILL_TOP+49,x
.f_no_sr:

    REP #$20                ; M=16 for row advance
.next_row_16:
    LDA !VWF_GOFF
    CLC
    ADC #$0004
    STA !VWF_GOFF

    SEP #$30                ; M=8, X=8
    INC !VWF_ROW
    LDA !VWF_ROW
    CMP #$10
    BEQ .done_rows
    CMP #$08
    BNE .inc_dst
    ; Row 8: switch DSTOFF from top ($0000..$000E) to bot ($0200..$020E)
    STZ !VWF_DSTOFF
    LDA #$02
    STA !VWF_DSTOFF+1
    BRL .row_loop

.inc_dst:
    INC !VWF_DSTOFF
    INC !VWF_DSTOFF
    BRL .row_loop

.done_rows:
    RTS

; -----------------------------------------------------------------------------
; vwf_check_password: Entry for $00:D941
; Checks player input at $0B44 against 6 passwords whose 16-bit pointers live
; at $00:DE83..$00:DE8E and whose NUL-terminated bytes live in Bank !UI_BANK ($28).
; Returns $CF = 1..6 on match, or 0 on mismatch (exact match to original $00:D941).
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_check_password:
    LDA $C5 : PHA
    LDA $C6 : PHA
    LDA $C7 : PHA

    STZ $D1
    LDA.b #!UI_BANK
    STA $C7
.pw_loop:
    LDA $D1
    ASL A
    TAX
    LDA.l $00DE83,x
    STA $C5
    LDA.l $00DE84,x
    STA $C6

    LDX #$00
    LDY #$00
.cmp_loop:
    LDA [$C5],y
    CMP $0B44,x
    BNE .next_pw
    CMP #$00
    BEQ .matched
    INX
    INY
    BRA .cmp_loop

.next_pw:
    INC $D1
    LDA $D1
    CMP #$06
    BCC .pw_loop

    PLA : STA $C7
    PLA : STA $C6
    PLA : STA $C5
    STZ $CF
    RTL

.matched:
    PLA : STA $C7
    PLA : STA $C6
    PLA : STA $C5
    LDA $D1
    INC A
    STA $CF
    RTL

; -----------------------------------------------------------------------------
; vwf_copy_2p_name: Entry for $00:95B9 (2-Player White name copy -> $0B3F..$0B44)
; Reads 16-bit Bank !UI_BANK pointer from $00:97CB..$00:97CC and copies up to
; 6 bytes (including NUL terminator, e.g. "ALICE\0") into WRAM $0B3F..$0B44.
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_copy_2p_name:
    LDA $C5 : PHA
    LDA $C6 : PHA
    LDA $C7 : PHA
    LDA.l $0097CB
    STA $C5
    LDA.l $0097CC
    STA $C6
    LDA.b #!UI_BANK
    STA $C7
    LDY #$00
.loop:
    LDA [$C5],y
    STA $0B3F,y
    BEQ .done
    INY
    CPY #$05
    BCC .loop
    LDA #$00
    STA $0B3F,y
.done:
    PLA : STA $C7
    PLA : STA $C6
    PLA : STA $C5
    RTL

; -----------------------------------------------------------------------------
; vwf_center_hud_name: Entry for $00:8979 (top-right/bottom-right match HUD name)
; Measures exact VWF width of NUL-terminated name at $0B3F (up to 6 chars) and
; sets $C3 = 198 + max(0, (48 - width) / 2) to center inside the 48-px slot.
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_center_hud_name:
    PHX : PHY
    LDY #$00
    STZ !VWF_ADV
.loop:
    LDA $0B3F,y
    BEQ .done
    TAX
    LDA.l !FONT_WIDTHS,x
    CLC
    ADC !VWF_ADV
    STA !VWF_ADV
    INY
    CPY #$06
    BCC .loop
.done:
    LDA #$30                ; 48 px nameplate slot width
    SEC
    SBC !VWF_ADV
    BCS .fit
    LDA #$00
.fit:
    LSR A
    CLC
    ADC #$C6                ; slot left X = 198 ($C6)
    STA $C3
    PLY : PLX
    RTL

; -----------------------------------------------------------------------------
; vwf_center_win_name: Entry for $00:8F80 ("<name> WINS!" board overlay X)
; Measures exact VWF width of $0B3F with +$08 extra spacing per char (matching
; $00:8F8D LDA #$08; STA $C8) and sets $C3 = 88 - span / 2 (works for 1..5 chars).
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_center_win_name:
    PHX : PHY
    LDY #$00
    STZ !VWF_ADV
.loop:
    LDA $0B3F,y
    BEQ .done
    TAX
    LDA.l !FONT_WIDTHS,x
    CLC
    ADC #$08                ; +$08 extra spacing per character
    ADC !VWF_ADV
    STA !VWF_ADV
    INY
    CPY #$06
    BCC .loop
.done:
    LDA !VWF_ADV
    CMP #$09
    BCC .empty
    SEC
    SBC #$09                ; subtract trailing +8 extra + 1 inter-glyph gap
    LSR A                   ; half-width
    STA !VWF_ADV
    LDA #$58                ; board center X = 88 ($58)
    SEC
    SBC !VWF_ADV
    STA $C3
    PLY : PLX
    RTL
.empty:
    LDA #$58
    STA $C3
    PLY : PLX
    RTL

; -----------------------------------------------------------------------------
; vwf_center_pw_name: Entry for $00:EAD3 (password reveal screen player name X)
; Measures exact VWF pixel width W of NUL-terminated $0B3F (up to 6 chars) and
; sets $C3 = 123 - floor(W / 2) (or 124 if empty) to center inside X=72..175.
; Entry/Exit: M=8, X=8
; -----------------------------------------------------------------------------
vwf_center_pw_name:
    PHX : PHY
    LDY #$00
    STZ !VWF_ADV
.loop:
    LDA $0B3F,y
    BEQ .done
    TAX
    LDA.l !FONT_WIDTHS,x
    CLC
    ADC !VWF_ADV
    STA !VWF_ADV
    INY
    CPY #$06
    BCC .loop
.done:
    LDA !VWF_ADV
    BEQ .empty
    LSR A                   ; floor(W / 2)
    STA !VWF_ADV
    LDA #$7B                ; 123 = floor((72 + 175) / 2)
    SEC
    SBC !VWF_ADV
    STA $C3
    PLY : PLX
    RTL
.empty:
    LDA #$7C                ; 124
    STA $C3
    PLY : PLX
    RTL

assert pc() <= $20C000
