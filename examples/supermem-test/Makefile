# Super Memoria test cartridge. Usage: make [BAUD=57600]   (needs sdasz80, sdldz80, python3)
# Copyright (C) 2026 Santiago Crespo
# SPDX-License-Identifier: 0BSD
NAME = supermem_gl2000
BAUD ?= 57600

all: $(NAME)_mirrored_AT28C256_32K.bin

out/serial.s: gen_serial.py
	python3 gen_serial.py $(BAUD)

out/main.rel: src/main.s
	@mkdir -p out
	sdasz80 -g -l -o $@ $<

out/serial.rel: out/serial.s
	sdasz80 -g -l -o $@ $<

out/supermem.ihx: out/main.rel out/serial.rel
	sdldz80 -n -m -w -i $@ -b CODE=0xC000 out/main.rel out/serial.rel
	@if grep -q "Undefined Global" out/supermem.map; then grep -A3 "Undefined Global" out/supermem.map; exit 1; fi

$(NAME)_mirrored_AT28C256_32K.bin: out/supermem.ihx mkcart.py
	python3 mkcart.py out/supermem.ihx out/supermem.map $(NAME)
	@cat out/usage.txt

test: all
	tests/run_tests.sh

clean:
	rm -rf out $(NAME)_16K.bin $(NAME)_mirrored_AT28C256_32K.bin
.PHONY: all clean test
