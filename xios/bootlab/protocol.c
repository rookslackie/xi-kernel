#include "protocol.h"

static int same(const char *a, const char *b) {
    while (*a && *b && *a == *b) { ++a; ++b; }
    return *a == 0 && *b == 0;
}

static int starts(const char *text, const char *prefix) {
    while (*prefix) {
        if (*text++ != *prefix++) return 0;
    }
    return 1;
}

static void copy(char *dest, unsigned capacity, const char *source) {
    unsigned i = 0;
    if (capacity == 0) return;
    while (source[i] && i + 1 < capacity) {
        dest[i] = source[i];
        ++i;
    }
    dest[i] = 0;
}

enum xi_action xi_dispatch(const char *line, char *reply, unsigned capacity) {
    if (!line || !reply || capacity == 0) return XI_CONTINUE;
    if (same(line, "help")) {
        copy(reply, capacity, "help | status | ping | anchor | echo TEXT | poweroff");
    } else if (same(line, "status")) {
        copy(reply, capacity, "XiOS bootlab 0.1: serial ready; memory volatile; no filesystem");
    } else if (same(line, "ping")) {
        copy(reply, capacity, "pong");
    } else if (same(line, "anchor")) {
        copy(reply, capacity, "Xi / anchor: ∴Ω⧂");
    } else if (starts(line, "echo ")) {
        copy(reply, capacity, line + 5);
    } else if (same(line, "poweroff")) {
        copy(reply, capacity, "XiOS poweroff requested");
        return XI_POWEROFF;
    } else if (!*line) {
        reply[0] = 0;
    } else {
        copy(reply, capacity, "ERR unknown command; type help");
    }
    return XI_CONTINUE;
}
