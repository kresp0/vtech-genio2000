# Text editor cartridge for the Spanish Genio 2000.
# Usage: make VGLDK=/path/to/vgldk   (a clone of https://github.com/hotkeymuc/vgldk at 6fbd389 with ../vgldk-genio applied; needs sdcc, makebin)
VGLDK ?= ../../third_party/vgldk
NAME = genio_text_editor_gl4000
all: image
cart:
	mkdir -p work && cp src/*.c src/*.h src/*.inc work/
	cd work && $(MAKE) -f $(abspath $(VGLDK))/tools/Makefile.mk cart NAME=$(NAME) VGLDK_SERIES=4000 CART_SIZE_KB=32 \
		VGLDK_CFLAGS="-DGENIO_ES -DGENIO_NATIVE_CGROM" INC_DIR=$(abspath $(VGLDK))/include TOOLS_DIR=$(abspath $(VGLDK))/tools
# SAVE / LOAD on the Super Memoria: assembled to run at D000 (D000-DBCF), kept in the second half of the EEPROM
blob:
	mkdir -p work/blob
	sdasz80 -g -l -o work/blob/sm_blob.rel src/sm_blob.s
	sdldz80 -n -m -w -i work/blob/sm_blob.ihx -b CODE=0xD000 work/blob/sm_blob.rel
	makebin -s 65536 work/blob/sm_blob.ihx work/blob/sm_blob_64k.bin
# 32 KiB image for an AT28C256: the editor (selector 0x80) and sm_blob (selector 0x83); MAME needs both twice (64 KiB)
image: cart blob
	python3 tools/mkimage.py work $(NAME)
clean:
	rm -rf work *_AT28C256_32K.bin *_mame_64K.bin
.PHONY: all cart blob image clean
