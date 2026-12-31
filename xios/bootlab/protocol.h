#ifndef XIOS_PROTOCOL_H
#define XIOS_PROTOCOL_H

/* Shared by the bare-metal kernel and the native host protocol emulator. */
enum xi_action { XI_CONTINUE = 0, XI_POWEROFF = 1 };
enum xi_action xi_dispatch(const char *line, char *reply, unsigned capacity);

#endif
