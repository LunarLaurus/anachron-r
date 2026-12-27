/* regression: a whole-program build that imports an OLEAUT32 function */
#include <windows.h>
#include <oleauto.h>
#include <stdio.h>
int main(void)
{
    BSTR s = SysAllocString(L"abc");
    printf("len %u\n", SysStringLen(s));
    SysFreeString(s);
    return 0;
}
