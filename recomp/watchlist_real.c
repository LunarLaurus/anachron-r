/* The real-CPU leg of test_watchlist.py, built with -m32: map the guest image at its own address, hand it the x87 control
 * word of the host being imitated, call the snippet and write its 256-byte result area. A fault is written as
 * "FAULT vector eip address" instead. usage: watchlist_real IMAGE ENTRY CW */
#define _GNU_SOURCE
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <ucontext.h>
#include <unistd.h>
#define BASE 0x400000u
#define SIZE 0x20000u
#define OUT 0x411000u
static char altstack[65536];
static void caught(int sig, siginfo_t *info, void *context) {
    const greg_t *g = ((ucontext_t *)context)->uc_mcontext.gregs; char line[96]; int n;
    (void)sig; (void)info;
    n = snprintf(line, sizeof line, "FAULT %d %08x %08x\n", (int)g[REG_TRAPNO], (unsigned)g[REG_EIP],
                 g[REG_TRAPNO] == 14 ? (unsigned)((ucontext_t *)context)->uc_mcontext.cr2 : 0u);
    if (write(1, line, (size_t)n) != n) _exit(3);
    _exit(0);
}
int main(int argc, char **argv) {
    static const int sigs[5] = {SIGSEGV, SIGFPE, SIGILL, SIGBUS, SIGTRAP};
    struct sigaction sa; stack_t st = {altstack, 0, sizeof altstack}; FILE *f; uint32_t entry; uint16_t cw; int k;
    uint8_t *m;
    if (argc != 4) return 2;
    m = mmap((void *)BASE, SIZE, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    if (m != (void *)BASE) return 2;
    if (!(f = fopen(argv[1], "rb")) || !fread(m, 1, SIZE, f)) return 2;
    fclose(f);
    entry = (uint32_t)strtoul(argv[2], 0, 16); cw = (uint16_t)strtoul(argv[3], 0, 16);
    memset(&sa, 0, sizeof sa); sa.sa_sigaction = caught; sa.sa_flags = SA_SIGINFO | SA_ONSTACK;
    sigaltstack(&st, 0);
    for (k = 0; k < 5; k++) sigaction(sigs[k], &sa, 0);
    __asm__ volatile("fninit\n\tfldcw %0" : : "m"(cw));
    __asm__ volatile("pushal\n\tcall *%%eax\n\tpopal" : : "a"(entry) : "memory", "cc");
    __asm__ volatile("fninit\n\temms");
    return write(1, (void *)OUT, 256) == 256 ? 0 : 3;
}
