#include "protocol.h"

#define COM1 0x3F8
#define XI_LINE_MAX 127

static inline void outb(unsigned short port, unsigned char value) {
    __asm__ volatile ("outb %0, %1" : : "a"(value), "Nd"(port));
}

static inline unsigned char inb(unsigned short port) {
    unsigned char value;
    __asm__ volatile ("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

static void serial_init(void) {
    outb(COM1 + 1, 0x00); /* disable interrupts */
    outb(COM1 + 3, 0x80); /* divisor latch */
    outb(COM1 + 0, 0x03); /* 38400 baud */
    outb(COM1 + 1, 0x00);
    outb(COM1 + 3, 0x03); /* 8 bits, no parity, one stop */
    outb(COM1 + 2, 0xC7); /* FIFO */
    outb(COM1 + 4, 0x0B);
}

static void putc_serial(char ch) {
    while (!(inb(COM1 + 5) & 0x20)) { }
    outb(COM1, (unsigned char)ch);
}

static void puts_serial(const char *text) {
    while (*text) {
        if (*text == '\n') putc_serial('\r');
        putc_serial(*text++);
    }
}

static char getc_serial(void) {
    while (!(inb(COM1 + 5) & 0x01)) { }
    return (char)inb(COM1);
}

void xi_kernel_main(unsigned magic, unsigned multiboot_info) {
    char line[XI_LINE_MAX + 1];
    char reply[XI_LINE_MAX + 1];
    unsigned length = 0;
    int overflow = 0;
    (void)multiboot_info;
    serial_init();
    if (magic != 0x2BADB002) {
        puts_serial("ERR invalid Multiboot entry\n");
        for (;;) __asm__ volatile ("hlt");
    }
    puts_serial("XiOS bootlab 0.1 ready\nxi> ");
    for (;;) {
        char ch = getc_serial();
        if (ch == '\r' || ch == '\n') {
            enum xi_action action;
            puts_serial("\n");
            if (overflow) {
                puts_serial("ERR line too long\nxi> ");
                length = 0;
                overflow = 0;
                continue;
            }
            line[length] = 0;
            action = xi_dispatch(line, reply, sizeof(reply));
            if (*reply) { puts_serial(reply); puts_serial("\n"); }
            if (action == XI_POWEROFF) {
                while (!(inb(COM1 + 5) & 0x40)) { }
                /* QEMU's isa-debug-exit device handles this; otherwise halt. */
                outb(0xF4, 0);
                for (;;) __asm__ volatile ("hlt");
            }
            length = 0;
            puts_serial("xi> ");
        } else if (ch == '\b' || ch == 127) {
            if (length && !overflow) { --length; puts_serial("\b \b"); }
        } else if ((unsigned char)ch >= 32) {
            if (length < XI_LINE_MAX && !overflow) {
                line[length++] = ch;
                putc_serial(ch);
            } else {
                overflow = 1;
            }
        }
    }
}
