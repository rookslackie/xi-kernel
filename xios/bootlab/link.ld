ENTRY(_start)

SECTIONS {
    . = 1M;
    .multiboot : { KEEP(*(.multiboot)) }
    . = ALIGN(4096);
    .text : { *(.text*) }
    . = ALIGN(4096);
    .rodata : { *(.rodata*) }
    . = ALIGN(4096);
    .data : { *(.data*) }
    . = ALIGN(4096);
    .bss : { *(COMMON) *(.bss*) }
    /DISCARD/ : { *(.eh_frame*) *(.comment*) *(.note*) }
}
