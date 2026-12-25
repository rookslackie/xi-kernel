CC ?= cc
LD ?= ld
PYTHON ?= python3
QEMU ?= qemu-system-i386
BUILD := build

.PHONY: all host check boot-smoke run clean
all: $(BUILD)/xios.elf host
host: $(BUILD)/protocol-host

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/boot.o: boot.S | $(BUILD)
	$(CC) -m32 -ffreestanding -c $< -o $@

$(BUILD)/kernel.o: kernel.c protocol.h | $(BUILD)
	$(CC) -m32 -O2 -std=c11 -Wall -Wextra -Werror -ffreestanding -fno-builtin -fno-pic -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -c $< -o $@

$(BUILD)/protocol-kernel.o: protocol.c protocol.h | $(BUILD)
	$(CC) -m32 -O2 -std=c11 -Wall -Wextra -Werror -ffreestanding -fno-builtin -fno-pic -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -c $< -o $@

$(BUILD)/xios.elf: $(BUILD)/boot.o $(BUILD)/kernel.o $(BUILD)/protocol-kernel.o link.ld
	$(LD) -m elf_i386 --build-id=none -T link.ld -o $@ $(BUILD)/boot.o $(BUILD)/kernel.o $(BUILD)/protocol-kernel.o

$(BUILD)/protocol-host: protocol.c protocol_host.c protocol.h | $(BUILD)
	$(CC) -O2 -std=c11 -Wall -Wextra -Werror protocol.c protocol_host.c -o $@

check: host
	$(PYTHON) -m unittest discover -s ../tests -v

boot-smoke: $(BUILD)/xios.elf
	$(PYTHON) test_qemu.py --qemu $(QEMU) --kernel $(BUILD)/xios.elf

run: $(BUILD)/xios.elf
	$(QEMU) -accel tcg -m 32M -kernel $(BUILD)/xios.elf -display none -monitor none -serial stdio -net none -device isa-debug-exit,iobase=0xf4,iosize=0x04

clean:
	rm -rf $(BUILD)
