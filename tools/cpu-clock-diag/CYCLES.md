# Kernels and T-state counts (generated, do not edit)

Entry: DE = N. Total kernel T = N * T_iter + T_fixed. Mark-to-mark T = kernel T + 7185
(transmitter after its first OUT 7022, glue 100, transmitter before its first OUT 63).
T_iter includes `ld b`, every DJNZ (13 T taken, 8 T on the last pass) and `dec de / ld a,d / or e / jp nz` (24 T).
No Z80 wait states are assumed; no prefixed or I/O instructions are used.

## Per iteration

| Pattern | Inner loops | T | M1 | mem read | mem write | fixed T |
|---|--:|--:|--:|--:|--:|--:|
| nop | 64 | 9050 | 2117 | 67 | 0 | 10 |
| djnz | 3 x djnz 256 | 10014 | 775 | 773 | 0 | 10 |
| jp | 27 | 9017 | 896 | 1758 | 0 | 10 |
| reg | 64 | 9050 | 2117 | 67 | 0 | 10 |
| add16 | 25 | 9151 | 830 | 28 | 0 | 10 |
| ramrd | 38 | 9032 | 1259 | 1257 | 0 | 20 |
| ramwr | 38 | 9032 | 1259 | 41 | 1216 | 20 |
| romrd | 38 | 9032 | 1259 | 1257 | 0 | 20 |
| stack | 14 | 8720 | 467 | 913 | 896 | 31 |

## Runs

| Pattern | In | s (approx.) | N | kernel T | mark-to-mark T |
|---|---|--:|--:|--:|--:|
| nop | ROM | 1 | 678 | 6135910 | 6143095 |
| nop | ROM | 5 | 3388 | 30661410 | 30668595 |
| nop | ROM | 10 | 6775 | 61313760 | 61320945 |
| nop | ROM | 30 | 20326 | 183950310 | 183957495 |
| djnz | ROM | 1 | 612 | 6128578 | 6135763 |
| djnz | ROM | 5 | 3062 | 30662878 | 30670063 |
| jp | ROM | 1 | 680 | 6131570 | 6138755 |
| jp | ROM | 5 | 3400 | 30657810 | 30664995 |
| reg | ROM | 1 | 678 | 6135910 | 6143095 |
| reg | ROM | 5 | 3388 | 30661410 | 30668595 |
| add16 | ROM | 1 | 670 | 6131180 | 6138365 |
| add16 | ROM | 5 | 3350 | 30655860 | 30663045 |
| ramrd | ROM | 1 | 679 | 6132748 | 6139933 |
| ramrd | ROM | 5 | 3394 | 30654628 | 30661813 |
| ramwr | ROM | 1 | 679 | 6132748 | 6139933 |
| ramwr | ROM | 5 | 3394 | 30654628 | 30661813 |
| romrd | ROM | 1 | 679 | 6132748 | 6139933 |
| romrd | ROM | 5 | 3394 | 30654628 | 30661813 |
| stack | ROM | 1 | 703 | 6130191 | 6137376 |
| stack | ROM | 5 | 3516 | 30659551 | 30666736 |
| nop | RAM | 1 | 678 | 6135910 | 6143095 |
| nop | RAM | 5 | 3388 | 30661410 | 30668595 |
| nop | RAM | 10 | 6775 | 61313760 | 61320945 |
| nop | RAM | 30 | 20326 | 183950310 | 183957495 |
| nop | RAM | 60 | 40653 | 367909660 | 367916845 |
| djnz | RAM | 1 | 612 | 6128578 | 6135763 |
| djnz | RAM | 5 | 3062 | 30662878 | 30670063 |
| jp | RAM | 1 | 680 | 6131570 | 6138755 |
| jp | RAM | 5 | 3400 | 30657810 | 30664995 |
| reg | RAM | 1 | 678 | 6135910 | 6143095 |
| reg | RAM | 5 | 3388 | 30661410 | 30668595 |
| add16 | RAM | 1 | 670 | 6131180 | 6138365 |
| add16 | RAM | 5 | 3350 | 30655860 | 30663045 |
| ramrd | RAM | 1 | 679 | 6132748 | 6139933 |
| ramrd | RAM | 5 | 3394 | 30654628 | 30661813 |
| ramwr | RAM | 1 | 679 | 6132748 | 6139933 |
| ramwr | RAM | 5 | 3394 | 30654628 | 30661813 |
| romrd | RAM | 1 | 679 | 6132748 | 6139933 |
| romrd | RAM | 5 | 3394 | 30654628 | 30661813 |
| stack | RAM | 1 | 703 | 6130191 | 6137376 |
| stack | RAM | 5 | 3516 | 30659551 | 30666736 |

## Source (ROM copy; the RAM copy is the same code linked at 0xC000)

### nop
```
k_nop_rom:
k_nop_rom_o:
	ld b, #64
k_nop_rom_i:
	nop          ; x32
	djnz k_nop_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_nop_rom_o
	ret
```

### djnz
```
k_djnz_rom:
k_djnz_rom_o:
	ld b, #0
k_djnz_rom_d0:	djnz k_djnz_rom_d0
	ld b, #0
k_djnz_rom_d1:	djnz k_djnz_rom_d1
	ld b, #0
k_djnz_rom_d2:	djnz k_djnz_rom_d2
	dec de
	ld a, d
	or a, e
	jp nz, k_djnz_rom_o
	ret
```

### jp
```
k_jp_rom:
k_jp_rom_o:
	ld b, #27
k_jp_rom_i:
	jp next          ; x32, each to the following instruction
	djnz k_jp_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_jp_rom_o
	ret
```

### reg
```
k_reg_rom:
k_reg_rom_o:
	ld b, #64
k_reg_rom_i:
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	inc c
	add a, c
	xor a, h
	ld h, l
	djnz k_reg_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_reg_rom_o
	ret
```

### add16
```
k_add16_rom:
k_add16_rom_o:
	ld b, #25
k_add16_rom_i:
	add hl, bc          ; x32
	djnz k_add16_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_add16_rom_o
	ret
```

### ramrd
```
k_ramrd_rom:
	ld hl, #0xD400
k_ramrd_rom_o:
	ld b, #38
k_ramrd_rom_i:
	ld a, (hl)          ; x32
	djnz k_ramrd_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_ramrd_rom_o
	ret
```

### ramwr
```
k_ramwr_rom:
	ld hl, #0xD400
k_ramwr_rom_o:
	ld b, #38
k_ramwr_rom_i:
	ld (hl), a          ; x32
	djnz k_ramwr_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_ramwr_rom_o
	ret
```

### romrd
```
k_romrd_rom:
	ld hl, #0x8000
k_romrd_rom_o:
	ld b, #38
k_romrd_rom_i:
	ld a, (hl)          ; x32
	djnz k_romrd_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_romrd_rom_o
	ret
```

### stack
```
k_stack_rom:
	push hl
k_stack_rom_o:
	ld b, #14
k_stack_rom_i:
	ex (sp), hl          ; x32
	djnz k_stack_rom_i
	dec de
	ld a, d
	or a, e
	jp nz, k_stack_rom_o
	pop hl
	ret
```

