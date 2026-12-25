/* Trick: __export entry points in a Windows 3.x module.
 * Why: Windows 3.x callbacks such as window procedures and dialog functions had to be marked __export,
 *      which emits the export prologue and the export-table bit. Programmers applied it with a plain keyword.
 */
#include <stdio.h>

int __export __far __pascal wndproc(int msg, int wparam, long lparam)
{
    if (msg == 1) {
        return wparam + (int)lparam;
    }
    return 0;
}

int __export __cdecl dlgtest(int code)
{
    return code * 2;
}

int main(void)
{
    int r;

    r = wndproc(1, 2, 3L);
    r += dlgtest(4);
    printf("export %d\n", r);
    return r & 0x7F;
}
