; sm_blob.s - SAVE and LOAD of the text editor on the Super Memoria RAM cartridge, in SMFS
; (docs/SMFS.md). Stored in the second half of the editor's EEPROM (selector 0x83), copied by the
; editor to D000 and run from there, so it keeps working while the editor's cartridge is out of the
; slot: it has its own LCD, keyboard and OFF code. Texts are NAME.TXT: LCD codes, 0x0A between lines.
; Parameters at P_* (set by the editor). P_RES = 0: saved, or loaded into P_BUF with P_LEN bytes.
; Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later

	.module	smblob
	.area	CODE
	.area	DATA

P_OP	= 0xDBD0		; 1 = save, 2 = load
P_RES	= 0xDBD1
P_BUF	= 0xDBD2
P_LEN	= 0xDBD4
P_CAP	= 0xDBD6
P_NAME	= 0xDBD8		; 16 bytes: NAME.TXT, kept between calls

HDR	= 0x8000		; SMFS, all in page 80: header, block table at 8080, directory 8100-84FF
MCRC	= 0x800C
TAB	= 0x8080
DIR	= 0x8100
NENT	= 32
ESIZE	= 32
NBLK	= 128
FIRSTB	= 5			; blocks 0-4: header, table, directory
MAXB	= 16			; blocks of the largest text the editor holds (3584 bytes) and more

K_INTRO	= 0x27
K_ANS	= 0x37
K_RIGHT	= 0x1F
K_LEFT	= 0x17
K_DEL	= 0x0E
K_N	= 0x2C
K_OFF	= 0x4F

	.area	CODE
entry::
	push	ix
	push	iy
	ld	a, #1
	ld	(P_RES), a
	xor	a
	ld	(offarm), a
	ld	(offcnt), a
	ld	h, a
	ld	l, a
	ld	(msg), hl
	ld	a, #0x0C		; LCD cursor off
	call	lcd_cmd
	call	pgsum
	ld	(edsum), hl
	ld	a, (P_OP)
	dec	a
	jp	nz, load

;---------------------------------------------------------------- save
save:
	call	getname
	jp	nz, finish
	call	swapin
	jp	nz, finish
	call	fscheck
	jr	z, 1$
	dec	a
	jp	nz, e_meta
	ld	hl, #t_fmt
	call	show4
	call	yesno
	jp	nz, finish
	call	format
	jp	nz, e_nocart
1$:	ld	hl, (P_LEN)		; blocks needed: (len + 255) / 256, at least 1
	ld	de, #255
	add	hl, de
	ld	a, h
	or	a
	jr	nz, 2$
	inc	a
2$:	ld	(need), a
	call	findname
	ld	a, #0xFF
	jr	nz, 3$
	ld	(oldent), ix
	ld	hl, #t_exists
	call	show4
	call	yesno
	jp	nz, finish
	ld	ix, (oldent)
	ld	a, 16(ix)		; the old chain is freed once the new copy is in place
	jr	4$
3$:	call	freeent
	jp	nz, e_dirfull
	ld	(oldent), ix
	ld	a, #0xFF
4$:	ld	(oldfirst), a
	call	pickblocks		; need free blocks into blks
	jp	c, e_full
	ld	hl, (P_BUF)		; data, with its CRC
	ld	(src), hl
	ld	hl, (P_LEN)
	ld	(left), hl
	ld	hl, #0xFFFF
	ld	(crc), hl
	ld	hl, #blks
	ld	a, (need)
	ld	b, a
5$:	push	bc
	push	hl
	ld	a, (hl)
	call	blkaddr
	call	putblock
	pop	hl
	pop	bc
	inc	hl
	djnz	5$
	call	pg80			; chain them in the table
	ld	hl, #blks
	ld	a, (need)
	ld	b, a
6$:	ld	e, (hl)
	inc	hl
	ld	a, (hl)
	dec	b
	jr	nz, 7$
	ld	a, #0xFF
7$:	ld	d, #>TAB
	push	af
	ld	a, e
	add	a, #<TAB
	ld	e, a
	pop	af
	ld	(de), a
	inc	b
	djnz	6$
	ld	de, (oldent)		; the entry: commits the new copy
	ld	hl, #P_NAME
	ld	bc, #16
	ldir
	ld	ix, (oldent)
	ld	a, (blks)
	ld	16(ix), a
	xor	a
	ld	17(ix), a
	ld	hl, (P_LEN)
	ld	18(ix), l
	ld	19(ix), h
	ld	hl, (crc)
	ld	20(ix), l
	ld	21(ix), h
	ld	b, #10
8$:	ld	22(ix), a
	inc	ix
	djnz	8$
	ld	a, (oldfirst)
	call	freechain
	call	metastore
	ld	a, #1			; read it back
	ld	(vmode), a
	ld	ix, (oldent)
	call	readfile
	jp	nz, e_verify
	xor	a
	ld	(P_RES), a
	ld	hl, #t_saved
	jp	done

;---------------------------------------------------------------- load
load:
	ld	hl, (P_LEN)
	ld	a, h
	or	l
	jr	z, 1$
	ld	hl, #t_lose
	call	show4
	call	yesno
	jp	nz, finish
1$:	call	swapin
	jp	nz, finish
	call	fscheck
	jr	z, 2$
	dec	a
	jp	z, e_nofmt
	jp	e_meta
2$:	ld	ix, #DIR-ESIZE
	call	nexttext
	jp	nz, e_none
3$:	ld	(oldent), ix		; the file picker
	call	pg80
	ld	hl, #t_pick
	ld	d, #0
	call	show
	push	ix
	pop	hl
	ld	de, #lbuf		; the name may fill all 16 bytes
	ld	bc, #16
	ldir
	xor	a
	ld	(de), a
	ld	hl, #lbuf
	ld	d, #1
	call	show
	ld	l, 18(ix)
	ld	h, 19(ix)
	call	dec5
	ld	hl, #lbuf
	ld	d, #2
	call	show
	ld	hl, #t_pick3
	ld	d, #3
	call	show
4$:	call	getkey
	ld	ix, (oldent)
	cp	#K_ANS
	jp	z, finish
	cp	#K_RIGHT
	jr	nz, 5$
	call	nexttext
	jr	z, 3$
	jr	4$
5$:	cp	#K_LEFT
	jr	nz, 6$
	call	prevtext
	jr	z, 3$
	jr	4$
6$:	cp	#K_INTRO
	jr	nz, 4$
	ld	l, 18(ix)
	ld	h, 19(ix)
	ld	de, (P_CAP)
	or	a
	sbc	hl, de
	jr	z, 7$
	jp	nc, e_big
7$:	xor	a
	ld	(vmode), a
	ld	(P_RES), a		; the document is overwritten from here
	ld	h, a
	ld	l, a
	ld	(P_LEN), hl
	call	readfile
	ld	b, #0
	jr	z, 8$
	or	a
	jp	nz, e_read		; a broken chain: the text stays empty
	inc	b			; read, but the CRC does not match
8$:	ld	ix, (oldent)
	ld	l, 18(ix)
	ld	h, 19(ix)
	ld	(P_LEN), hl
	ld	hl, #t_loaded
	ld	a, b
	or	a
	jr	z, done
	ld	hl, #t_ecrc
	jr	done

;---------------------------------------------------------------- end: back to the program's cartridge

e_meta:	ld	hl, #t_emeta
	jr	done
e_nocart:
	ld	hl, #t_enocart
	jr	done
e_dirfull:
	ld	hl, #t_edir
	jr	done
e_full:	ld	hl, #t_efull
	jr	done
e_verify:
	ld	hl, #t_everify
	jr	done
e_nofmt:
	ld	hl, #t_enofmt
	jr	done
e_none:	ld	hl, #t_enone
	jr	done
e_big:	ld	hl, #t_ebig
	jr	done
e_read:	ld	hl, #t_eread
done:	ld	(msg), hl
finish:
	call	pgsum
	ld	de, (edsum)
	or	a
	sbc	hl, de
	jr	z, 3$
1$:	ld	hl, (msg)		; two rows of result, then the request
	ld	a, h
	or	l
	jr	nz, 2$
	ld	hl, #t_empty2
2$:	ld	d, #0
	call	show
	inc	hl
	ld	d, #1
	call	show
	ld	hl, #t_back
	ld	d, #2
	call	show
	inc	hl
	ld	d, #3
	call	show
	call	getkey
	cp	#K_INTRO
	jr	nz, 1$
	call	pgsum
	ld	de, (edsum)
	or	a
	sbc	hl, de
	jr	nz, 1$
3$:	call	pg80
	pop	iy
	pop	ix
	ret

;---------------------------------------------------------------- dialogues

; Z: the Super Memoria (or anything that is not the program's cartridge) is in; NZ: cancelled.
swapin:	ld	hl, #t_ins
	call	show4
	call	getkey
	cp	#K_ANS
	jr	z, 2$
	cp	#K_INTRO
	jr	nz, swapin
	call	pgsum
	ld	de, (edsum)
	or	a
	sbc	hl, de
	jr	nz, 1$
	ld	hl, #t_still
	call	show4
	call	getkey
	jr	swapin
1$:	xor	a
	ret
2$:	or	a			; A = K_ANS: NZ
	ret

; Z = INTRO, NZ = N.
yesno:	call	getkey
	cp	#K_INTRO
	ret	z
	cp	#K_N
	jr	nz, yesno
	or	a
	ret

; The name into P_NAME: up to 12 characters typed, then ".TXT", zero-padded to 16. Z = accepted.
getname:
	ld	hl, #P_NAME		; keep the last name if it is a valid one
	ld	b, #12
1$:	ld	a, (hl)
	or	a
	jr	z, 3$
	cp	#0x2E			; the extension: dropped here, added back at the end
	jr	z, 3$
	call	namechr
	jr	nz, 2$
	inc	hl
	djnz	1$
2$:	ld	hl, #P_NAME		; not a name: start empty
3$:	ld	(hl), #0
	inc	hl
	ld	a, l
	cp	#<(P_NAME+16)
	jr	nz, 3$
4$:	ld	hl, #P_NAME
	ld	de, #lbuf
	ld	bc, #13
	ldir
	xor	a
	ld	hl, #lbuf
	ld	bc, #13
	cpir
	dec	hl
	ld	(hl), #0x5F		; the name and a cursor on row 1
	inc	hl
	ld	(hl), #0
	ld	a, #12
	sub	c
	ld	(nlen), a
	ld	hl, #t_name
	call	show4
	ld	hl, #lbuf
	ld	d, #1
	call	show
	ld	a, (nlen)
	ld	e, a
	ld	d, #0
	ld	hl, #P_NAME
	add	hl, de			; HL = the terminator
	call	getkey
	cp	#K_ANS
	jr	z, 9$
	cp	#K_INTRO
	jr	z, 8$
	cp	#K_DEL
	jr	nz, 7$
	ld	a, e
	or	a
	jr	z, 4$
	dec	hl
	ld	(hl), #0
	jr	4$
7$:	cp	#64
	jr	nc, 4$
	push	hl
	ld	e, a
	ld	hl, #keytab
	add	hl, de
	ld	c, (hl)
	pop	hl
	ld	a, c
	or	a
	jr	z, 4$
	ld	a, (nlen)
	cp	#12
	jr	nc, 4$
	or	a
	jr	nz, 71$
	ld	a, c			; no leading space
	cp	#0x20
	jr	z, 4$
71$:	ld	(hl), c
	jr	4$
8$:	ld	a, e			; accept: drop trailing spaces, add .TXT
	or	a
	jr	z, 4$
81$:	dec	hl
	ld	a, (hl)
	cp	#0x20
	jr	nz, 82$
	ld	(hl), #0
	jr	81$
82$:	inc	hl
	ex	de, hl
	ld	hl, #t_ext
	ld	bc, #4
	ldir
	xor	a
	ret
9$:	or	a			; A = K_ANS: NZ
	ret

; Z if A is a character a name may have (A-Z, 0-9, space).
namechr:
	cp	#0x20
	ret	z
	cp	#0x30
	jr	c, 1$
	cp	#0x3A
	jr	c, 2$
	cp	#0x41
	jr	c, 1$
	cp	#0x5B
	jr	c, 2$
1$:	or	a			; never 0 here: NZ
	ret
2$:	cp	a
	ret

;---------------------------------------------------------------- SMFS (docs/SMFS.md)

pg80:	ld	a, #0x80
	out	(0x03), a
	ret
pg81:	ld	a, #0x81
	out	(0x03), a
	ret

; HL = 16-bit sum of the 16 KiB at 8000 with selector 80 (tells the program's cartridge from any other).
pgsum:	call	pg80
	ld	hl, #0
	ld	de, #0x8000
1$:	ld	a, (de)
	add	a, l
	ld	l, a
	jr	nc, 2$
	inc	h
2$:	inc	de
	ld	a, d
	cp	#0xC0
	jr	c, 1$
	ret

; DE = CRC-16/CCITT (poly 1021) updated with A. Destroys A.
crcbyte:
	push	bc
	xor	d
	ld	d, a
	ld	b, #8
1$:	sla	e
	rl	d
	jr	nc, 2$
	ld	a, d
	xor	#0x10
	ld	d, a
	ld	a, e
	xor	#0x21
	ld	e, a
2$:	djnz	1$
	pop	bc
	ret

; DE = CRC of the block table and the directory (8080-84FF).
metacrc:
	call	pg80
	ld	hl, #TAB
	ld	de, #0xFFFF
1$:	ld	a, (hl)
	call	crcbyte
	inc	hl
	ld	a, h
	cp	#0x85
	jr	nz, 1$
	ret

metastore:
	call	metacrc
	ld	(MCRC), de
	ret

; Z: an SMFS cartridge with good metadata. NZ: A = 1 not SMFS, 2 metadata CRC wrong.
fscheck:
	call	pg80
	ld	hl, #magic
	ld	de, #HDR
	ld	b, #8
1$:	ld	a, (de)
	cp	(hl)
	jr	nz, 2$
	inc	hl
	inc	de
	djnz	1$
	call	metacrc
	ld	hl, (MCRC)
	or	a
	sbc	hl, de
	ret	z
	ld	a, #2
	or	a
	ret
2$:	ld	a, #1
	or	a
	ret

; Writes an empty SMFS. NZ if the cartridge does not keep what is written.
format:	call	pg80
	ld	hl, #HDR		; 8000-84FF to zero, checking that it is writable
	ld	bc, #0x0500
1$:	ld	(hl), #0
	ld	a, (hl)
	or	a
	ret	nz
	inc	hl
	dec	bc
	ld	a, b
	or	c
	jr	nz, 1$
	ld	hl, #magic
	ld	de, #HDR
	ld	bc, #8
	ldir
	ld	hl, #TAB		; blocks 0-4 belong to the file system
	ld	b, #FIRSTB
2$:	ld	(hl), #0xFE
	inc	hl
	djnz	2$
	call	metastore
	xor	a
	ret

; IX = the entry named P_NAME, Z if found.
findname:
	call	pg80
	ld	ix, #DIR
	ld	b, #NENT
1$:	push	ix
	pop	hl
	ld	de, #P_NAME
	ld	c, #16
2$:	ld	a, (de)
	cp	(hl)
	jr	nz, 3$
	inc	hl
	inc	de
	dec	c
	jr	nz, 2$
	ld	a, 0(ix)
	or	a
	jr	z, 3$
	xor	a
	ret
3$:	ld	de, #ESIZE
	add	ix, de
	djnz	1$
	or	#1
	ret

; IX = the first empty entry, Z if there is one.
freeent:
	call	pg80
	ld	ix, #DIR
	ld	de, #ESIZE
	ld	b, #NENT
1$:	ld	a, 0(ix)
	or	a
	ret	z
	add	ix, de
	djnz	1$
	or	#1
	ret

; From IX, the next (prevtext: previous) entry whose name ends in ".TXT" into IX, Z if found.
nexttext:
	ld	de, #ESIZE
	ld	bc, #DIR+NENT*ESIZE
	jr	txtscan
prevtext:
	ld	de, #-ESIZE
	ld	bc, #DIR-ESIZE
txtscan:
	add	ix, de
	push	ix
	pop	hl
	or	a
	sbc	hl, bc
	jr	z, 4$
	ld	a, 0(ix)
	or	a
	jr	z, txtscan
	push	ix			; the extension: the 4 bytes before the terminator (or the end)
	pop	hl
	push	bc
	ld	bc, #16
	xor	a
	cpir
	jr	nz, 1$
	dec	hl
1$:	ld	bc, #-4
	add	hl, bc
	push	de
	ld	de, #t_ext
	ld	b, #4
2$:	ld	a, (de)
	cp	(hl)
	jr	nz, 3$
	inc	hl
	inc	de
	djnz	2$
3$:	pop	de
	pop	bc
	jr	nz, txtscan
	ret
4$:	or	#1
	ret

; Puts the first `need` free blocks in blks; carry if there are fewer.
pickblocks:
	call	pg80
	ld	hl, #TAB+FIRSTB
	ld	de, #blks
	ld	a, (need)
	ld	c, a
	ld	b, #NBLK-FIRSTB
1$:	ld	a, (hl)
	or	a
	jr	nz, 2$
	ld	a, l
	sub	#<TAB
	ld	(de), a
	inc	de
	dec	c
	ret	z
2$:	inc	hl
	djnz	1$
	scf
	ret

; Frees the chain that starts at block A (FF: nothing).
freechain:
	push	af
	call	pg80
	pop	af
1$:	cp	#FIRSTB
	ret	c
	cp	#NBLK
	ret	nc
	add	a, #<TAB
	ld	l, a
	ld	h, #>TAB
	ld	a, (hl)
	ld	(hl), #0
	jr	1$

; Block A: its page selected, HL = its address (blocks 00-3F: page 80, 40-7F: page 81).
blkaddr:
	ld	l, #0
	cp	#0x40
	jr	nc, 1$
	add	a, #0x80
	ld	h, a
	jp	pg80
1$:	add	a, #0x40
	ld	h, a
	jp	pg81

; Writes 256 bytes at HL: up to `left` bytes from `src` (into the CRC), then zeros.
putblock:
	ex	de, hl
	ld	hl, (src)
	ld	bc, (left)
1$:	ld	a, b
	or	c
	jr	z, 2$
	ld	a, (hl)
	inc	hl
	dec	bc
	push	de
	ld	de, (crc)
	push	af
	call	crcbyte
	ld	(crc), de
	pop	af
	pop	de
	jr	3$
2$:	xor	a
3$:	ld	(de), a
	inc	e
	jr	nz, 1$
	ld	(src), hl
	ld	(left), bc
	ret

; Follows the file of entry IX into P_BUF (vmode 0) or compares it with P_BUF (vmode 1).
; Z: read (and equal) with the right CRC. NZ with A = 1: a broken chain or a difference; A = 0: wrong CRC.
readfile:
	ld	l, 18(ix)
	ld	h, 19(ix)
	ld	(left), hl
	ld	l, 20(ix)
	ld	h, 21(ix)
	ld	(want), hl
	ld	hl, (P_BUF)
	ld	(src), hl
	ld	hl, #0xFFFF
	ld	(crc), hl
	ld	a, 16(ix)
	ld	c, #NBLK
1$:	ld	(cur), a
	ld	hl, (left)
	ld	a, h
	or	l
	jr	z, 3$
	ld	a, (cur)
	cp	#FIRSTB
	jr	c, 2$
	cp	#NBLK
	jr	nc, 2$
	push	bc
	call	blkaddr
	call	getblock
	pop	bc
	jr	nz, 2$
	call	pg80
	ld	a, (cur)
	add	a, #<TAB
	ld	l, a
	ld	h, #>TAB
	ld	a, (hl)
	dec	c
	jr	nz, 1$
2$:	call	pg80
	ld	a, #1
	or	a
	ret
3$:	call	pg80
	ld	hl, (crc)		; Z if the CRC matches; A = 0 either way (the chain was good)
	ld	de, (want)
	xor	a
	sbc	hl, de
	ld	a, #0			; NZ with A = 0: everything read, CRC wrong
	ret

; Up to 256 bytes of the block at HL to (src), or compared with it; NZ on a difference.
getblock:
	ld	de, (src)
	ld	bc, (left)
1$:	ld	a, b
	or	c
	jr	z, 4$
	ld	a, (vmode)
	or	a
	ld	a, (hl)
	jr	z, 2$
	ex	de, hl
	cp	(hl)
	ex	de, hl
	ret	nz
	jr	3$
2$:	ld	(de), a
3$:	push	de
	ld	de, (crc)
	call	crcbyte
	ld	(crc), de
	pop	de
	inc	de
	dec	bc
	inc	l
	jr	nz, 1$
4$:	ld	(src), de
	ld	(left), bc
	xor	a
	ret

; lbuf = HL in decimal, 5 digits, then " bytes".
dec5:	ld	de, #lbuf
	ld	bc, #-10000
	call	1$
	ld	bc, #-1000
	call	1$
	ld	bc, #-100
	call	1$
	ld	bc, #-10
	call	1$
	ld	a, l
	add	a, #0x30
	ld	(de), a
	inc	de
	push	hl
	ld	hl, #t_bytes
	ld	bc, #7
	ldir
	pop	hl
	ret
1$:	ld	a, #0x2F
2$:	inc	a
	add	hl, bc
	jr	c, 2$
	sbc	hl, bc
	ld	(de), a
	inc	de
	ret

;---------------------------------------------------------------- LCD, keyboard, OFF

lcd_cmd:
	out	(0x0A), a
	jr	lcd_wait
lcd_dat:
	out	(0x0B), a
lcd_wait:
	push	bc
	ld	b, #40
	djnz	.
	pop	bc
	ret

; Row D = the string at HL, padded to 20 cells; HL ends on its terminator.
show:	push	de
	ld	a, d
	add	a, a
	add	a, a
	ld	e, a
	add	a, a
	add	a, a
	add	a, e
	ld	e, a
	ld	d, #0
	push	hl
	ld	hl, #map4
	add	hl, de
	ex	de, hl
	pop	hl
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
	pop	de
	ret

; Four strings from HL on rows 0-3.
show4:	ld	d, #0
1$:	call	show
	inc	hl
	inc	d
	ld	a, d
	cp	#4
	jr	c, 1$
	ret

map4:	.db	0,1,2,3,8,9,10,11,12,13,14,15,24,25,26,27,28,29,30,31
	.db	64,65,66,67,72,73,74,75,76,77,78,79,88,89,90,91,92,93,94,95
	.db	4,5,6,7,16,17,18,19,20,21,22,23,32,33,34,35,36,37,38,39
	.db	68,69,70,71,80,81,82,83,84,85,86,87,96,97,98,99,100,101,102,103

; A = first key down in columns 1-7 (row * 8 + column; rows 8-12 from 0x40), or FF. Destroys B, C.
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
3$:	ld	b, #8
	jr	5$
4$:	ld	b, #0
5$:	rrca
	jr	c, 6$
	inc	b
	jr	5$
6$:	ld	a, b
	add	a, a
	add	a, a
	add	a, a
	add	a, c
	push	af
	xor	a
	out	(0x10), a
	pop	af
	ret

; One scan, then about 5 ms. OFF held for about 1.2 s (after being seen released) switches the unit off.
kscan:	call	kb_scan
	push	af
	ld	b, #5
1$:	push	bc
	ld	bc, #235
2$:	dec	bc
	ld	a, b
	or	c
	jr	nz, 2$
	pop	bc
	djnz	1$
	pop	af
	cp	#K_OFF
	jr	z, 3$
	push	af
	ld	a, #1
	ld	(offarm), a
	xor	a
	ld	(offcnt), a
	pop	af
	ret
3$:	ld	a, (offarm)
	or	a
	jr	z, 4$
	ld	a, (offcnt)
	inc	a
	ld	(offcnt), a
	cp	#220
	jr	nc, poweroff
4$:	ld	a, #0xFF
	ret

; A = the next key pressed: all keys up, then the same key in two scans.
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


;---------------------------------------------------------------- data

magic:	.db	0x55, 0xAA, 0xEE, 0x53, 0x4D, 0x46, 0x53, 0x01	; 55 AA EE "SMFS" version 1
t_ext:	.ascii	".TXT"
; Name characters by key (row * 8 + column)
keytab:	.db	0x00, 0x00, 0x32, 0x34, 0x36, 0x38, 0x30, 0x00, 0x00, 0x31, 0x33, 0x35, 0x37, 0x39, 0x00, 0x00
	.db	0x00, 0x51, 0x45, 0x54, 0x55, 0x4F, 0x00, 0x00, 0x00, 0x41, 0x53, 0x46, 0x48, 0x4B, 0x00, 0x00
	.db	0x00, 0x5A, 0x44, 0x47, 0x4A, 0x4C, 0x00, 0x00, 0x00, 0x00, 0x58, 0x56, 0x4E, 0x00, 0x00, 0x00
	.db	0x00, 0x20, 0x43, 0x42, 0x4D, 0x00, 0x00, 0x00, 0x00, 0x00, 0x57, 0x52, 0x59, 0x49, 0x50, 0x00


t_ins:	.asciz	"Cambia el cartucho"
	.asciz	"del editor por la"
	.asciz	"SUPER MEMORIA: INTRO"
	.asciz	"RESPUESTA: anular"
t_still: .asciz	"Sigue puesto el"
	.asciz	"cartucho del editor."
	.asciz	""
	.asciz	"INTRO: seguir"
t_name:	.asciz	"GUARDAR COMO (.TXT):"
	.asciz	""
	.asciz	"INTRO=si  BORRAR=<-"
	.asciz	"RESPUESTA: anular"
t_fmt:	.asciz	"No tiene formato"
	.asciz	"SMFS. FORMATEAR?"
	.asciz	"Se borra todo."
	.asciz	"INTRO=si  N=no"
t_exists: .asciz "Ya hay un texto con"
	.asciz	"ese nombre."
	.asciz	"SUSTITUIR? INTRO=si"
	.asciz	"N=no"
t_lose:	.asciz	"CARGAR borra el"
	.asciz	"texto actual."
	.asciz	"INTRO=si  N=no"
	.asciz	""
t_pick:	.asciz	"CARGAR (<- ->):"
t_pick3: .asciz	"INTRO=si  RESP.=no"
t_bytes: .asciz	" bytes"
t_back:	.asciz	"Pon el cartucho del"
	.asciz	"editor y pulsa INTRO"
t_empty2: .db	0, 0
t_saved: .asciz	"GUARDADO."
	.asciz	""
t_loaded: .asciz "CARGADO."
	.asciz	""
t_ecrc:	.asciz	"CARGADO, pero el CRC"
	.asciz	"no coincide."
t_emeta: .asciz	"ERROR en el indice:"
	.asciz	"no se ha tocado nada"
t_enocart: .asciz "No se puede escribir"
	.asciz	"en el cartucho."
t_edir:	.asciz	"DIRECTORIO LLENO."
	.asciz	""
t_efull: .asciz	"MEMORIA LLENA."
	.asciz	""
t_everify: .asciz "ERROR: lo guardado"
	.asciz	"no coincide."
t_enofmt: .asciz "No tiene formato"
	.asciz	"SMFS."
t_enone: .asciz	"No hay textos."
	.asciz	""
t_ebig:	.asciz	"Texto demasiado"
	.asciz	"grande."
t_eread: .asciz	"ERROR AL LEER: el"
	.asciz	"texto queda vacio."

;---------------------------------------------------------------- variables (not initialised)
	.area	DATA
edsum:	.ds	2
msg:	.ds	2
oldent:	.ds	2
src:	.ds	2
left:	.ds	2
crc:	.ds	2
want:	.ds	2
offarm:	.ds	1
offcnt:	.ds	1
need:	.ds	1
oldfirst: .ds	1
cur:	.ds	1
vmode:	.ds	1
nlen:	.ds	1
blks:	.ds	MAXB+1
lbuf:	.ds	18
