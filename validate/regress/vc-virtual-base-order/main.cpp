/* regression: classes with a virtual base, so the compiler makes thunks and deleting destructors */
#include <stdio.h>
struct Base { long b; Base() : b(1) {} virtual ~Base() {} virtual long get() const { return b; } };
struct Left : virtual Base { long l; Left() : l(2) {} long get() const { return l + b; } };
struct Right : virtual Base { long r; Right() : r(3) {} long get() const { return r + b; } };
struct Diamond : Left, Right { long d; Diamond() : d(4) {} long get() const { return d + Left::get() + Right::get(); } };
int main()
{
    Diamond *p = new Diamond();
    Base *base = p;
    printf("%ld %ld\n", p->get(), base->get());
    delete base;
    return 0;
}
