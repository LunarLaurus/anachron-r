/* native/fault.c: the guest's unmapped first 64 KB */
#ifndef FAULT_H
#define FAULT_H
#include <stddef.h>
#define FAULT_LOW 0x10000u
extern void *fault_jmp[5];                      /* set with __builtin_setjmp by the run loop */
extern unsigned fault_at; extern int fault_write;   /* the guest address, and whether it was a write */
void fault_guard(void *start, size_t len);
#endif
