/* link case: reads a string from the program's own resources */
#include <windows.h>
#include <stdio.h>
#define IDS_HELLO 101

int main(void)
{
    char buf[64];
    if (LoadStringA(GetModuleHandleA(NULL), IDS_HELLO, buf, sizeof(buf)) > 0) printf("%s\n", buf);
    else printf("missing\n");
    return 0;
}
