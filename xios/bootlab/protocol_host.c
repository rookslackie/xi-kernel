#include <stdio.h>
#include <string.h>
#include "protocol.h"

/* Runs the kernel's exact command dispatcher as a native process. This does
 * not emulate a CPU or replace the QEMU boot test. */
int main(void) {
    char line[129]; /* 127 characters, newline, NUL */
    char reply[128];
    int ch;
    int overflow;
    enum xi_action action;
    puts("XiOS protocol emulator 0.1 ready");
    fputs("xi> ", stdout);
    fflush(stdout);
    while (fgets(line, sizeof(line), stdin)) {
        size_t len = strlen(line);
        overflow = len && line[len - 1] != '\n' && !feof(stdin);
        if (overflow) while ((ch = getchar()) != '\n' && ch != EOF) { }
        if (overflow) {
            puts("ERR line too long");
        } else {
            if (len && line[len - 1] == '\n') line[--len] = 0;
            if (len && line[len - 1] == '\r') line[--len] = 0;
            action = xi_dispatch(line, reply, sizeof(reply));
            if (*reply) puts(reply);
            if (action == XI_POWEROFF) return 0;
        }
        fputs("xi> ", stdout);
        fflush(stdout);
    }
    return 0;
}
