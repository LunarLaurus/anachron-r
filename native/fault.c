/* Reads and writes through a null pointer, for native/modules.c. On Windows the first 64 KB of a process are never
 * mapped, so such an access raises an exception, and Microsoft's compilers catch it: that is how they come to print
 * INTERNAL COMPILER ERROR. The guest's first 64 KB get the same protection here. The handler jumps back to the run
 * loop, which hands the guest the exception. A file of its own, because windows.h and pass.c use the same names. */
#include <stddef.h>
#include <stdint.h>
#include "fault.h"
void *fault_jmp[5];
unsigned fault_at; int fault_write;
static uint8_t *low; static size_t low_len;
static void land(void) { __builtin_longjmp(fault_jmp, 1); }

#ifdef _WIN32
#include <windows.h>
static LONG CALLBACK caught(EXCEPTION_POINTERS *e) {
    const EXCEPTION_RECORD *r = e->ExceptionRecord; uintptr_t at;
    if (r->ExceptionCode != EXCEPTION_ACCESS_VIOLATION || r->NumberParameters < 2) return EXCEPTION_CONTINUE_SEARCH;
    at = (uintptr_t)r->ExceptionInformation[1];
    if (at < (uintptr_t)low || at >= (uintptr_t)low + low_len) return EXCEPTION_CONTINUE_SEARCH;
    fault_at = (unsigned)(at - (uintptr_t)low); fault_write = r->ExceptionInformation[0] == 1;
#ifdef _WIN64          /* resume in land(), as if just called: no unwinding through the recompiled code */
    e->ContextRecord->Rip = (DWORD64)(uintptr_t)land; e->ContextRecord->Rsp = ((e->ContextRecord->Rsp - 256) & ~(DWORD64)15) - 8;
#else
    e->ContextRecord->Eip = (DWORD)(uintptr_t)land; e->ContextRecord->Esp = ((e->ContextRecord->Esp - 256) & ~(DWORD)15) - 4;
#endif
    return EXCEPTION_CONTINUE_EXECUTION;
}
void fault_guard(void *start, size_t len) {
    DWORD old;
    low = start; low_len = len;
    if (VirtualProtect(start, len, PAGE_NOACCESS, &old)) AddVectoredExceptionHandler(1, caught);
}
#else
#include <signal.h>
#include <string.h>
#include <sys/mman.h>
#include <ucontext.h>
static void caught(int sig, siginfo_t *info, void *context) {
    uintptr_t at = (uintptr_t)info->si_addr;
    if (at < (uintptr_t)low || at >= (uintptr_t)low + low_len) { signal(sig, SIG_DFL); return; }     /* a real crash: let it happen */
    fault_at = (unsigned)(at - (uintptr_t)low); fault_write = 0;
#if defined REG_ERR
    fault_write = (((ucontext_t *)context)->uc_mcontext.gregs[REG_ERR] & 2) != 0;
#else
    (void)context;
#endif
    land();
}
void fault_guard(void *start, size_t len) {
    struct sigaction sa;
    low = start; low_len = len;
    memset(&sa, 0, sizeof sa); sa.sa_sigaction = caught; sa.sa_flags = SA_SIGINFO | SA_NODEFER; sigemptyset(&sa.sa_mask);
    if (!mprotect(start, len, PROT_NONE)) { sigaction(SIGSEGV, &sa, NULL); sigaction(SIGBUS, &sa, NULL); }
}
#endif
