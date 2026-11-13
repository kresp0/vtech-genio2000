; supermem-test: a test cartridge for the "Super Memoria" RAM cartridge of the VTech Genio 2000.
; The loader copies the program to RAM; the user swaps the test cartridge for the Super Memoria and the
; program probes it, keeping its contents. Every screen line is also sent as "# text" on the serial
; port (printer DATA0), with "R" result lines and "D" dump lines for supermem.py.
; Copyright (C) 2026 Santiago Crespo
; SPDX-License-Identifier: 0BSD

	.module	supermem
	.area	CODE
	.area	DATA

CRCHI	= 0xD000		; CRC-16/CCITT tables, built at start-up (below DB00: the firmware's RAM is left alone)
CRCLO	= 0xD100
STACK	= 0xDFF0

K_INTRO	= 0x27			; keys: row * 8 + column; matrix-2 rows: 0x40 + (row - 8) * 8 + column
K_N	= 0x2C
K_REP	= 0x0E
K_OFF	= 0x4F

;---------------------------------------------------------------- ROM part (never runs after the swap,
; except rom_back)
	.area	LOADER (ABS)
	.org	0x8000
	.db	0x55, 0xAA, 0x59, 0x45
	di
	ld	sp, #STACK
	ld	hl, #0x8100
	ld	de, #s_CODE
	ld	bc, #l_CODE
	ldir
	jp	start

; Jumped to from RAM once the test cartridge is back and its CRC matches: runs from the cartridge again
rom_back::
	ld	a, #'Y
	ld	(romres), a
	ld	d, #2
	ld	hl, #s_inrom
	call	show
	jp	rom_done
s_inrom: .asciz	"Running from ROM: OK"

;---------------------------------------------------------------- RAM part
	.area	CODE

start::
	ld	sp, #STACK
	xor	a
	out	(0x10), a		; serial line idle (mark)
	ld	(offarm), a
	ld	(offcnt), a
	call	lcd_init
	call	crc_init
	ld	a, #0x80
	call	crc_page
	ld	(romcrc), de
	ld	hl, #s_banner
	call	tx_str
	call	tx_crlf
	call	lb_clr
	ld	hl, #s_rromcrc
	call	lb_str
	ld	hl, (romcrc)
	call	lb_hex16
	call	lb_send

again:
	ld	a, #'-
	ld	(wrres), a
	ld	(cellres), a
	ld	(keepres), a
	ld	(swapres), a
	ld	(romres), a
	xor	a
	ld	(npg), a
	ld	a, #0x80
	call	setpg
	call	cls
	ld	hl, #t_insert
	call	show4
	call	wait_intro

;---------------------------------------------------------------- 1. read only
probe:
	call	cls
	ld	d, #0
	ld	hl, #s_reading
	call	show
	ld	de, #crc1
	call	crc_all
	ld	a, #0x80
	call	setpg
	ld	hl, (crc1)
	ld	de, (romcrc)
	or	a
	sbc	hl, de
	jr	nz, 1$
	ld	hl, #t_still
	call	show4
	call	wait_intro
	jr	probe
1$:	call	lb_clr			; header bytes, for the log
	ld	hl, #s_rhead
	call	lb_str
	ld	hl, #0x8000
	ld	b, #16
2$:	ld	a, (hl)
	call	lb_hex8
	inc	hl
	djnz	2$
	call	lb_send

	call	lb_clr			; signature of a formatted cartridge (firmware: 55 AA EE at 8000, BB 46 at 8006)
	ld	hl, #s_sig
	call	lb_str
	ld	hl, #0x8000
	ld	b, #3
3$:	ld	a, (hl)
	call	lb_hex8
	inc	hl
	djnz	3$
	ld	a, #0x20
	call	lb_chr
	ld	a, (0x8006)
	call	lb_hex8
	ld	a, (0x8007)
	call	lb_hex8
	ld	hl, #sigref
	ld	de, #0x8000
	ld	b, #8
	ld	c, #'Y
4$:	ld	a, (hl)
	or	a
	jr	z, 5$			; 0 = byte not checked
	ld	a, (de)
	cp	(hl)
	jr	z, 5$
	ld	c, #'N
5$:	inc	hl
	inc	de
	djnz	4$
	ld	hl, #s_fmt
	ld	a, c
	cp	#'Y
	jr	z, 6$
	ld	hl, #s_nofmt
6$:	call	lb_str
	ld	d, #0
	call	lb_show

	ld	hl, #0x8000		; the same byte everywhere: nothing answers, or a blank chip
	ld	a, (hl)
	ld	b, #0
7$:	cp	(hl)
	jr	nz, 8$
	inc	hl
	djnz	7$
	ld	d, #3
	ld	hl, #s_blank
	call	show
8$:	ld	hl, #crc1
	call	show_crcs
	call	next

;---------------------------------------------------------------- 2. dump to the PC
dump:
	call	cls
	ld	hl, #t_dump
	call	show4
	call	yesno
	jr	nz, nodump
	call	cls
	ld	d, #0
	ld	hl, #s_topc
	call	show
	ld	hl, #pages
	ld	b, #3
1$:	push	bc
	ld	a, (hl)
	push	hl
	call	dump_page
	pop	hl
	pop	bc
	inc	hl
	djnz	1$
	ld	d, #1
	ld	hl, #s_dumped
	call	show
	call	next
nodump:

;---------------------------------------------------------------- 3. does a write reach the cartridge?
write:
	call	cls
	ld	hl, #t_write
	call	show4
	call	yesno
	jp	nz, summary
	call	cls
	ld	a, #0x81
	call	setpg
	ld	hl, #0xBFFF
	ld	a, (hl)
	ld	(wx), a
	cpl
	ld	(hl), a
	ld	a, (hl)
	ld	(wy), a
	ld	a, (wx)
	ld	(hl), a
	ld	a, (hl)
	ld	(wz), a
	ld	a, #0x80
	call	setpg
	call	lb_clr
	ld	hl, #s_wr1
	call	lb_str
	ld	a, (wx)
	call	lb_hex8
	ld	hl, #s_wr2
	call	lb_str
	ld	a, (wx)
	cpl
	call	lb_hex8
	ld	d, #0
	call	lb_show
	call	lb_clr
	ld	hl, #s_wr3
	call	lb_str
	ld	a, (wy)
	call	lb_hex8
	ld	hl, #s_wr4
	call	lb_str
	ld	a, (wz)
	call	lb_hex8
	ld	d, #1
	call	lb_show
	ld	a, (wx)			; Y: written and put back, N: no write seen, ?: anything else
	ld	b, a
	ld	a, (wy)
	cp	b
	ld	c, #'N
	jr	z, 2$
	ld	c, #'?
	cpl
	cp	b
	jr	nz, 2$
	ld	a, (wz)
	cp	b
	jr	nz, 2$
	ld	c, #'Y
2$:	ld	a, c
	ld	(wrres), a
	ld	hl, #s_wrok
	cp	#'Y
	jr	z, 3$
	ld	hl, #s_wrno
	cp	#'N
	jr	z, 3$
	ld	hl, #s_wrodd
3$:	ld	d, #2
	call	show
	call	next
	ld	a, (wrres)
	cp	#'Y
	jp	nz, summary

;---------------------------------------------------------------- 4. address lines and page bits
lines:
	call	cls
	ld	hl, #0
	ld	(amask), hl
	ld	(emask), hl
	ld	a, #0x80
	ld	(ap1), a
	ld	(ap2), a
	ld	hl, #0xBFFF
	ld	(aa1), hl
	ld	de, #1
1$:	push	de			; window line k: BFFF against BFFF with bit k cleared
	ld	hl, #0xBFFF
	ld	a, h
	xor	d
	ld	h, a
	ld	a, l
	xor	e
	ld	l, a
	ld	(aa2), hl
	call	alias
	pop	de
	ld	hl, #amask
	dec	a
	jr	z, 2$
	ld	hl, #emask
	dec	a
	jr	nz, 3$
2$:	ld	a, (hl)
	or	e
	ld	(hl), a
	inc	hl
	ld	a, (hl)
	or	d
	ld	(hl), a
3$:	sla	e
	rl	d
	bit	6, d
	jr	z, 1$

	call	lb_clr
	ld	hl, (amask)
	ld	de, (emask)
	ld	a, h
	or	l
	or	d
	or	e
	jr	nz, 4$
	ld	hl, #s_lines
	call	lb_str
	jr	5$
4$:	ld	hl, #s_alias
	call	lb_str
	ld	hl, (amask)
	call	lb_hex16
	ld	a, #0x20
	call	lb_chr
	ld	hl, (emask)
	call	lb_hex16
5$:	ld	d, #0
	call	lb_show
	call	lb_clr
	ld	hl, #s_ramask
	call	lb_str
	ld	hl, (amask)
	call	lb_hex16
	ld	a, #0x20
	call	lb_chr
	ld	hl, (emask)
	call	lb_hex16
	call	lb_send

	ld	a, #0x80		; page pairs, at BFFF
	ld	b, #0x81
	call	pagepair
	ld	(same1), a
	ld	a, #0x80
	ld	b, #0x83
	call	pagepair
	ld	(same3), a
	ld	a, #0x81
	ld	b, #0x83
	call	pagepair
	ld	(same13), a
	ld	hl, #pgl		; distinct pages
	ld	(hl), #0x80
	inc	hl
	ld	c, #1
	ld	a, (same1)
	cp	#'N
	jr	nz, 6$
	ld	(hl), #0x81
	inc	hl
	inc	c
6$:	ld	a, (same3)
	cp	#'N
	jr	nz, 7$
	ld	a, (same13)
	cp	#'N
	jr	nz, 7$
	ld	(hl), #0x83
	inc	c
7$:	ld	a, c
	ld	(npg), a

	call	lb_clr
	ld	hl, #s_p81
	call	lb_str
	ld	a, (same1)
	call	lb_chr
	ld	hl, #s_p83
	call	lb_str
	ld	a, (same3)
	call	lb_chr
	ld	d, #1
	call	lb_show
	call	lb_clr
	ld	hl, #s_p13
	call	lb_str
	ld	a, (same13)
	call	lb_chr
	ld	hl, #s_size
	call	lb_str
	ld	a, (npg)		; 16 KiB a page
	dec	a
	add	a, a
	add	a, a
	ld	e, a
	ld	d, #0
	ld	hl, #s_kib
	add	hl, de
	call	lb_str
	ld	d, #2
	call	lb_show
	call	next

;---------------------------------------------------------------- 5. every cell of every distinct page
celltest:
	call	cls
	ld	a, #'Y
	ld	(cellres), a
	ld	hl, #pgl
	ld	a, (npg)
	ld	b, a
	ld	d, #0xFF
1$:	push	bc
	push	hl
	push	de
	ld	a, (hl)
	ld	(curpg), a
	call	cells
	ld	(nbad), hl
	ld	a, #0x80
	call	setpg
	call	lb_clr
	ld	hl, (nbad)
	ld	a, h
	or	l
	jr	nz, 2$
	ld	hl, #s_cpage
	call	lb_str
	ld	a, (curpg)
	call	lb_hex8
	ld	hl, #s_ok
	call	lb_str
	jr	3$
2$:	ld	a, #'N			; "pp bad nnnn @aaaa": count and first address
	ld	(cellres), a
	ld	a, (curpg)
	call	lb_hex8
	ld	hl, #s_bad
	call	lb_str
	ld	hl, (nbad)
	call	lb_hex16
	ld	hl, #s_at
	call	lb_str
	ld	hl, (fbad)
	call	lb_hex16
3$:	pop	de
	inc	d
	call	lb_show
	pop	hl
	inc	hl
	pop	bc
	djnz	1$
	call	next

;---------------------------------------------------------------- 6. contents unchanged by the tests
keep:
	call	cls
	ld	de, #crc2
	call	crc_all
	ld	hl, #crc2
	call	show_crcs
	ld	hl, #crc1
	ld	de, #crc2
	call	cmp_crcs
	ld	(keepres), a
	ld	hl, #s_kept
	cp	#'Y
	jr	z, 1$
	ld	hl, #s_changed
1$:	ld	d, #0
	call	show
	call	next

;---------------------------------------------------------------- 7. remove and put back the Super Memoria
swap:
	call	cls
	ld	hl, #t_swap
	call	show4
	call	yesno
	jr	nz, home
	call	cls
	ld	de, #crc3
	call	crc_all
	ld	hl, #crc3
	call	show_crcs
	ld	hl, #crc2
	ld	de, #crc3
	call	cmp_crcs
	ld	(swapres), a
	ld	hl, #s_swapok
	cp	#'Y
	jr	z, 1$
	ld	hl, #s_swapbad
1$:	ld	d, #0
	call	show
	ld	d, #3
	ld	hl, #s_nextrep
	call	show
2$:	call	getkey
	cp	#K_REP
	jr	z, swap
	cp	#K_INTRO
	jr	nz, 2$

;---------------------------------------------------------------- 8. back to the test cartridge
home:
	call	cls
	ld	hl, #t_home
	call	show4
	call	yesno
	jr	nz, summary
	ld	a, #0x80
	call	crc_page
	ld	hl, (romcrc)
	or	a
	sbc	hl, de
	jr	nz, 1$
	ld	hl, (0x8000)
	ld	de, #0xAA55
	or	a
	sbc	hl, de
	jr	nz, 1$
	ld	hl, (0x8002)
	ld	de, #0x4559
	or	a
	sbc	hl, de
	jp	z, rom_back
1$:	ld	a, #'N
	ld	(romres), a
	ld	d, #2
	ld	hl, #s_notrom
	call	show
	call	getkey
	jr	home
rom_done::
	call	next

;---------------------------------------------------------------- summary
summary:
	call	cls
	call	lb_clr
	ld	hl, #s_swr
	call	lb_str
	ld	a, (wrres)
	call	lb_chr
	ld	hl, #s_scell
	call	lb_str
	ld	a, (cellres)
	call	lb_chr
	ld	d, #0
	call	lb_show
	call	lb_clr
	ld	hl, #s_spages
	call	lb_str
	ld	a, (npg)
	or	a
	jr	nz, 1$
	ld	a, #'-
	call	lb_chr
	jr	3$
1$:	ld	b, a
	ld	hl, #pgl
2$:	ld	a, (hl)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	inc	hl
	djnz	2$
3$:	ld	d, #1
	call	lb_show
	call	lb_clr
	ld	hl, #s_skeep
	call	lb_str
	ld	a, (keepres)
	call	lb_chr
	ld	hl, #s_sswap
	call	lb_str
	ld	a, (swapres)
	call	lb_chr
	ld	hl, #s_srom
	call	lb_str
	ld	a, (romres)
	call	lb_chr
	ld	d, #2
	call	lb_show
	ld	d, #3
	ld	hl, #s_again
	call	show
	call	lb_clr			; one line for the PC: wr cells pages keep swap rom
	ld	hl, #s_rsum
	call	lb_str
	ld	a, (wrres)
	call	lb_chr
	ld	a, (cellres)
	call	lb_chr
	ld	a, (npg)
	add	a, #'0
	call	lb_chr
	ld	a, (keepres)
	call	lb_chr
	ld	a, (swapres)
	call	lb_chr
	ld	a, (romres)
	call	lb_chr
	call	lb_send
4$:	call	getkey
	cp	#K_REP
	jp	z, again
	jr	4$

;---------------------------------------------------------------- tests

; Port 0x03 = A. Only 0x80, 0x81 and 0x83 are ever passed.
setpg:	out	(0x03), a
	ret

; CRC of pages 80, 81, 83 into the three words at DE.
crc_all:
	ld	hl, #pages
	ld	b, #3
1$:	push	bc
	push	hl
	push	de
	ld	a, (hl)
	call	crc_page
	ld	b, d
	ld	c, e
	pop	hl
	ld	(hl), c
	inc	hl
	ld	(hl), b
	inc	hl
	ex	de, hl
	pop	hl
	inc	hl
	pop	bc
	djnz	1$
	ret

; CRC of the 16 KiB of page A into DE.
crc_page:
	call	setpg
	ld	hl, #0x8000
	ld	bc, #0x4000
	ld	de, #0xFFFF
	jp	crc_upd

; The three CRCs at HL on rows 1 ("80:cccc 81:cccc") and 2 ("83:cccc"), logged.
show_crcs:
	push	hl
	call	lb_clr
	pop	hl
	ld	a, #0x80
	call	crc_one
	ld	a, #0x20
	call	lb_chr
	ld	a, #0x81
	call	crc_one
	push	hl
	ld	d, #1
	call	lb_show
	call	lb_clr
	pop	hl
	ld	a, #0x83
	call	crc_one
	ld	d, #2
	jp	lb_show
; "pp:cccc" for page A and the CRC at HL; HL += 2
crc_one:
	call	lb_hex8
	ld	a, #':
	call	lb_chr
	ld	e, (hl)
	inc	hl
	ld	d, (hl)
	inc	hl
	ex	de, hl
	call	lb_hex16
	ex	de, hl
	ret

; A = 'Y' if the three CRCs at HL equal those at DE, else 'N'.
cmp_crcs:
	ld	b, #6
	ld	c, #'Y
1$:	ld	a, (de)
	cp	(hl)
	jr	z, 2$
	ld	c, #'N
2$:	inc	hl
	inc	de
	djnz	1$
	ld	a, c
	ret

; Do (ap1, aa1) and (ap2, aa2) reach the same cell? Writes 5A and A5, puts both bytes back.
; A = 0 distinct, 1 same cell, 2 anything else (a value read back wrong).
alias:
	ld	a, (ap1)
	call	setpg
	ld	hl, (aa1)
	ld	a, (hl)
	ld	(ax1), a
	ld	a, (ap2)
	call	setpg
	ld	hl, (aa2)
	ld	a, (hl)
	ld	(ax2), a
	ld	a, (ap1)
	call	setpg
	ld	hl, (aa1)
	ld	(hl), #0x5A
	ld	a, (ap2)
	call	setpg
	ld	hl, (aa2)
	ld	(hl), #0xA5
	ld	a, (ap1)
	call	setpg
	ld	hl, (aa1)
	ld	a, (hl)
	ld	(ay), a
	ld	a, (ap2)
	call	setpg
	ld	hl, (aa2)
	ld	a, (ax2)
	ld	(hl), a
	cp	(hl)
	jr	nz, 2$
	ld	a, (ap1)
	call	setpg
	ld	hl, (aa1)
	ld	a, (ax1)
	ld	(hl), a
	cp	(hl)
	jr	nz, 2$
	ld	a, #0x80
	call	setpg
	ld	a, (ay)
	cp	#0xA5
	ld	a, #1
	ret	z
	ld	a, (ay)
	cp	#0x5A
	ld	a, #0
	ret	z
2$:	ld	a, #0x80
	call	setpg
	ld	a, #2
	ret

; Pages A and B at BFFF: 'Y' same cell, 'N' distinct, '?' error. Also an "R page" line.
pagepair:
	ld	(ap1), a
	ld	a, b
	ld	(ap2), a
	ld	hl, #0xBFFF
	ld	(aa1), hl
	ld	(aa2), hl
	call	alias
	ld	c, #'N
	or	a
	jr	z, 1$
	ld	c, #'Y
	dec	a
	jr	z, 1$
	ld	c, #'?
1$:	push	bc
	call	lb_clr
	ld	hl, #s_rpage
	call	lb_str
	ld	a, (ap1)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	ld	a, (ap2)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	pop	bc
	push	bc
	ld	a, c
	call	lb_chr
	call	lb_send
	pop	bc
	ld	a, c
	ret

; Every byte x of page A: write ~x, check, write x, check. HL = errors, fbad = first bad address.
cells:
	call	setpg
	ld	hl, #0x8000
	ld	de, #0
1$:	ld	a, (hl)
	ld	c, a
	cpl
	ld	(hl), a
	cp	(hl)
	jr	nz, 3$
	ld	(hl), c
	ld	a, c
	cp	(hl)
	jr	nz, 4$
2$:	inc	hl
	ld	a, h
	cp	#0xC0
	jr	c, 1$
	ex	de, hl
	ret
3$:	ld	(hl), c
4$:	inc	de
	ld	a, e
	dec	a
	or	d
	jr	nz, 2$
	ld	(fbad), hl
	jr	2$

; Send page A as 512 lines "D pp aaaa <32 bytes in hex> cccc" (cccc = CRC of the 32 bytes), then
; "E pp cccc" (CRC of the page).
dump_page:
	ld	(curpg), a
	call	setpg
	ld	hl, #0x8000
1$:	push	hl
	ld	de, #dbuf
	ld	bc, #32
	ldir
	call	lb_clr
	ld	hl, #s_rd
	call	lb_str
	ld	a, (curpg)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	pop	hl
	push	hl
	call	lb_hex16
	ld	a, #0x20
	call	lb_chr
	ld	hl, #dbuf
	ld	b, #32
2$:	ld	a, (hl)
	call	lb_hex8
	inc	hl
	djnz	2$
	ld	a, #0x20
	call	lb_chr
	ld	hl, #dbuf
	ld	bc, #32
	ld	de, #0xFFFF
	call	crc_upd
	ex	de, hl
	call	lb_hex16
	call	lb_send
	pop	hl
	ld	de, #32
	add	hl, de
	ld	a, l
	or	a
	jr	nz, 3$
	ld	a, h
	and	#0x07
	jr	nz, 3$
	push	hl			; every 2 KiB: progress on row 1
	call	lb_clr
	ld	hl, #s_dpage
	call	lb_str
	ld	a, (curpg)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	pop	hl
	push	hl
	call	lb_hex16
	ld	hl, #LBUF
	ld	d, #1
	call	lcd_row
	pop	hl
3$:	ld	a, h
	cp	#0xC0
	jp	c, 1$
	ld	a, (curpg)
	call	crc_page
	push	de
	call	lb_clr
	ld	hl, #s_re
	call	lb_str
	ld	a, (curpg)
	call	lb_hex8
	ld	a, #0x20
	call	lb_chr
	pop	hl
	call	lb_hex16
	call	lb_send
	ld	a, #0x80
	jp	setpg

;---------------------------------------------------------------- CRC-16/CCITT (poly 1021, init FFFF)

crc_init:
	ld	c, #0
1$:	ld	h, c
	ld	l, #0
	ld	b, #8
2$:	add	hl, hl
	jr	nc, 3$
	ld	a, h
	xor	#0x10
	ld	h, a
	ld	a, l
	xor	#0x21
	ld	l, a
3$:	djnz	2$
	ex	de, hl
	ld	h, #>CRCHI
	ld	l, c
	ld	(hl), d
	inc	h
	ld	(hl), e
	inc	c
	jr	nz, 1$
	ret

; DE = CRC updated with BC bytes at HL. Destroys A, B, C, H, L.
crc_upd:
1$:	ld	a, (hl)
	xor	d
	push	hl
	ld	l, a
	ld	h, #>CRCHI
	ld	a, (hl)
	xor	e
	ld	d, a
	inc	h
	ld	e, (hl)
	pop	hl
	inc	hl
	dec	bc
	ld	a, b
	or	c
	jr	nz, 1$
	ret

;---------------------------------------------------------------- line buffer: LCD row and serial log

lb_clr:	ld	hl, #LBUF
	ld	(LBP), hl
	ld	(hl), #0
	ret

; Append A. Keeps every register.
lb_chr:	push	hl
	ld	hl, (LBP)
	ld	(hl), a
	inc	hl
	ld	(hl), #0
	ld	(LBP), hl
	pop	hl
	ret

; Append the string at HL (HL ends after it).
lb_str:	ld	a, (hl)
	or	a
	ret	z
	call	lb_chr
	inc	hl
	jr	lb_str

lb_hex8:
	push	af
	rrca
	rrca
	rrca
	rrca
	call	hexdig
	call	lb_chr
	pop	af
	push	af
	call	hexdig
	call	lb_chr
	pop	af
	ret

lb_hex16:
	ld	a, h
	call	lb_hex8
	ld	a, l
	jr	lb_hex8

hexdig:	and	#0x0F
	add	a, #0x90
	daa
	adc	a, #0x40
	daa
	ret

; The buffer on LCD row D and, as "# text", on the serial port.
lb_show:
	push	bc
	push	de
	push	hl
	ld	hl, #LBUF
	call	lcd_row
	ld	a, (LBUF)
	or	a
	jr	z, 1$
	ld	hl, #s_hash
	call	tx_str
	call	lb_send
1$:	pop	hl
	pop	de
	pop	bc
	ret

; The buffer as a line on the serial port.
lb_send:
	ld	hl, #LBUF
	call	tx_str
	jp	tx_crlf

; String HL on row D (logged).
show:	push	hl
	call	lb_clr
	pop	hl
	call	lb_str
	jr	lb_show

; Four strings from HL on rows 0-3.
show4:	ld	d, #0
1$:	push	de
	call	show
	inc	hl
	pop	de
	inc	d
	ld	a, d
	cp	#4
	jr	c, 1$
	ret

; "INTRO=next" on row 3 and wait for INTRO.
next:	ld	d, #3
	ld	hl, #s_next
	call	show
wait_intro:
1$:	call	getkey
	cp	#K_INTRO
	jr	nz, 1$
	ret

; Z = INTRO, NZ = N.
yesno:	call	getkey
	cp	#K_INTRO
	ret	z
	cp	#K_N
	jr	nz, yesno
	or	a
	ret

;---------------------------------------------------------------- serial (tx_byte is in out/serial.s)

tx_str:	ld	a, (hl)
	or	a
	ret	z
	push	bc
	ld	c, a
	call	tx_byte
	pop	bc
	inc	hl
	jr	tx_str

tx_crlf:
	push	hl
	ld	hl, #s_crlf
	call	tx_str
	pop	hl
	ret

;---------------------------------------------------------------- LCD (no busy flag: fixed waits)

lcd_init:
	ld	hl, #lcdini
	ld	b, #8
1$:	ld	a, (hl)
	out	(0x0A), a
	ld	a, #3
	call	delay_ms
	inc	hl
	djnz	1$
	ret
lcdini:	.db	0x38, 0x38, 0x38, 0x38, 0x01, 0x02, 0x0C, 0x06

lcd_cmd:
	out	(0x0A), a
	jr	lcd_wait
lcd_dat:
	out	(0x0B), a
; about 85 us; keeps every register but A and F
lcd_wait:
	push	bc
	ld	b, #40
	djnz	.
	pop	bc
	ret

; Row D gets the string at HL, padded with spaces to 20 cells. Destroys A, B, D, E, F.
lcd_row:
	push	hl
	ld	a, d
	add	a, a
	add	a, a
	ld	e, a
	add	a, a
	add	a, a
	add	a, e
	ld	e, a
	ld	d, #0
	ld	hl, #map4
	add	hl, de
	ex	de, hl
	pop	hl
	push	hl
	ld	b, #20
1$:	ld	a, (de)
	or	#0x80
	call	lcd_cmd
	ld	a, (hl)
	or	a
	jr	z, 2$
	inc	hl
	jr	3$
2$:	ld	a, #0x20
3$:	call	lcd_dat
	inc	de
	djnz	1$
	pop	hl
	ret

cls:	ld	d, #0
1$:	push	de
	ld	hl, #s_empty
	call	lcd_row
	pop	de
	inc	d
	ld	a, d
	cp	#4
	jr	c, 1$
	ret

; DDRAM address of each cell of the 4 x 20 screen (gl4000 map)
map4:	.db	0,1,2,3,8,9,10,11,12,13,14,15,24,25,26,27,28,29,30,31
	.db	64,65,66,67,72,73,74,75,76,77,78,79,88,89,90,91,92,93,94,95
	.db	4,5,6,7,16,17,18,19,20,21,22,23,32,33,34,35,36,37,38,39
	.db	68,69,70,71,80,81,82,83,84,85,86,87,96,97,98,99,100,101,102,103

;---------------------------------------------------------------- keyboard, OFF, delays

; A = milliseconds (1-255). Keeps B, C, D, E, H, L.
delay_ms:
	push	bc
	push	de
	ld	d, a
1$:	ld	bc, #235
2$:	dec	bc
	ld	a, b
	or	c
	jr	nz, 2$
	dec	d
	jr	nz, 1$
	pop	de
	pop	bc
	ret

; A = first key down in columns 1-7, or FF. Column 0 is never selected: it would pull the serial line low.
; Destroys B, C, F.
kb_scan:
	ld	c, #1
1$:	ld	a, #1
	ld	b, c
2$:	add	a, a
	djnz	2$
	out	(0x10), a
	ld	b, #4
	djnz	.
	in	a, (0x10)
	cpl
	or	a
	jr	nz, 4$
	in	a, (0x11)
	cpl
	and	#0x1F
	jr	nz, 3$
	inc	c
	ld	a, c
	cp	#8
	jr	c, 1$
	xor	a
	out	(0x10), a
	dec	a
	ret
3$:	ld	b, #8			; matrix 2: rows 8-12
	jr	5$
4$:	ld	b, #0
5$:	rrca
	jr	c, 6$
	inc	b
	jr	5$
6$:	ld	a, b			; (row bits found) A = row * 8 + column
	add	a, a
	add	a, a
	add	a, a
	add	a, c
	push	af
	xor	a
	out	(0x10), a
	pop	af
	ret

; One scan, then 5 ms. OFF held for about 1.2 s (once it has been seen released) switches the unit off;
; OFF itself reads as no key.
kscan:	call	kb_scan
	push	af
	ld	a, #5
	call	delay_ms
	pop	af
	cp	#K_OFF
	jr	z, 1$
	push	af
	ld	a, #1
	ld	(offarm), a
	xor	a
	ld	(offcnt), a
	pop	af
	ret
1$:	ld	a, (offarm)
	or	a
	jr	z, 2$
	ld	a, (offcnt)
	inc	a
	ld	(offcnt), a
	cp	#220
	jr	nc, poweroff
2$:	ld	a, #0xFF
	ret

; A = the next key pressed (all keys up first, then the same key in two scans).
getkey:	push	bc
1$:	call	kscan
	inc	a
	jr	nz, 1$
2$:	call	kscan
	cp	#0xFF
	jr	z, 2$
	push	af
	call	kscan
	pop	bc
	cp	b
	jr	nz, 2$
	pop	bc
	ret

; The power-off sequence verified on the unit
poweroff:
	di
	ld	a, #0x01
	out	(0x12), a
1$:	halt
	jr	1$

;---------------------------------------------------------------- text

pages:	.db	0x80, 0x81, 0x83
sigref:	.db	0x55, 0xAA, 0xEE, 0, 0, 0, 0xBB, 0x46

t_insert:
	.asciz	"SUPER MEMORIA TEST"
	.asciz	"Now running in RAM."
	.asciz	"Swap: insert SUPER"
	.asciz	"MEMORIA, press INTRO"
t_still:
	.asciz	"This is still the"
	.asciz	"test cartridge."
	.asciz	"Insert SUPER MEMORIA"
	.asciz	"and press INTRO."
t_dump:	.asciz	"Send the 3 pages to"
	.asciz	"the PC (serial)?"
	.asciz	""
	.asciz	"INTRO=yes  N=no"
t_write:
	.asciz	"Write tests: each"
	.asciz	"byte is put back."
	.asciz	"Run them?"
	.asciz	"INTRO=yes  N=no"
t_swap:	.asciz	"Hot swap: remove and"
	.asciz	"reinsert SUPER"
	.asciz	"MEMORIA, then INTRO."
	.asciz	"N=skip"
t_home:	.asciz	"Put the TEST cart"
	.asciz	"back in, then INTRO."
	.asciz	""
	.asciz	"N=skip"

s_banner: .asciz "# SUPERMEM-TEST 1.0 (Genio 2000)"
s_rromcrc: .asciz "R romcrc "
s_rhead: .asciz	"R head "
s_rpage: .asciz	"R page "
s_ramask: .asciz "R lines "
s_rsum:	.asciz	"R summary "
s_rd:	.asciz	"D "
s_re:	.asciz	"E "
s_hash:	.asciz	"# "
s_crlf:	.db	13, 10, 0
s_empty: .db	0
s_reading: .asciz "Reading..."
s_sig:	.asciz	"Sig "
s_fmt:	.asciz	" fmt"
s_nofmt: .asciz	" none"
s_blank: .asciz	"Same byte: no cart?"
s_next:	.asciz	"INTRO=next"
s_nextrep: .asciz "INTRO=next REPETIR"
s_dumped: .asciz "Sent."
s_topc:	.asciz	"Dump to the PC:"
s_dpage: .asciz	"Sending "
s_wr1:	.asciz	"81:BFFF "
s_wr2:	.asciz	" wrote "
s_wr3:	.asciz	"read "
s_wr4:	.asciz	" put back "
s_wrok:	.asciz	"Writes work."
s_wrno:	.asciz	"NO WRITE seen."
s_wrodd: .asciz	"Odd answer."
s_lines: .asciz	"A0-A13 ok"
s_alias: .asciz	"A "
s_p81:	.asciz	"80=81? "
s_p83:	.asciz	"  80=83? "
s_p13:	.asciz	"81=83? "
s_size:	.asciz	"  Size "
s_kib:	.asciz	"16K"
	.asciz	"32K"
	.asciz	"48K"
s_cpage: .asciz	"Cells "
s_ok:	.asciz	" ok"
s_bad:	.asciz	" bad "
s_at:	.asciz	" @"
s_kept:	.asciz	"Contents unchanged."
s_changed: .asciz "CONTENTS CHANGED!"
s_swapok: .asciz "Same after swap."
s_swapbad: .asciz "CHANGED by the swap!"
s_notrom: .asciz "Not the test cart."
s_swr:	.asciz	"Writes:"
s_scell: .asciz	"  Cells:"
s_spages: .asciz "Pages: "
s_skeep: .asciz	"Kept:"
s_sswap: .asciz	" Swap:"
s_srom:	.asciz	" ROM:"
s_again: .asciz	"REPETIR=again  OFF"

;---------------------------------------------------------------- variables (not initialised)
	.area	DATA
romcrc:	.ds	2
crc1:	.ds	6
crc2:	.ds	6
crc3:	.ds	6
offarm:	.ds	1
offcnt:	.ds	1
curpg:	.ds	1
wx:	.ds	1
wy:	.ds	1
wz:	.ds	1
ap1:	.ds	1
ap2:	.ds	1
aa1:	.ds	2
aa2:	.ds	2
ax1:	.ds	1
ax2:	.ds	1
ay:	.ds	1
amask:	.ds	2
emask:	.ds	2
same1:	.ds	1
same3:	.ds	1
same13:	.ds	1
npg:	.ds	1
pgl:	.ds	3
nbad:	.ds	2
fbad:	.ds	2
wrres:	.ds	1
cellres: .ds	1
keepres: .ds	1
swapres: .ds	1
romres:	.ds	1
LBP:	.ds	2
LBUF:	.ds	96
dbuf:	.ds	32
