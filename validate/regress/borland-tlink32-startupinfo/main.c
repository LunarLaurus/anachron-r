/* regression: reads the start-up structure and prints only the flags, never the handle values */
#include <windows.h>
#include <stdio.h>
int main(void)
{
    STARTUPINFOA si;
    memset(&si, 0, sizeof(si));
    GetStartupInfoA(&si);
    printf("size %lu\n", (unsigned long)si.cb);
    printf("flags set %d\n", (si.dwFlags & STARTF_USESTDHANDLES) != 0);
    return 0;
}
