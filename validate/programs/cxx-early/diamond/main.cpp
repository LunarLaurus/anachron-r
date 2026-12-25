/* corpus: virtual base diamond, with a trace of constructor and destructor order
   exercises: virtual base subobjects, most-derived initialisation of a virtual base, virtual calls through base pointers, delete through a base pointer
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

/* Every constructor and destructor appends its name, so the order is checked as text. */
static char trace[512];
static int fails;

static void note(const char *what)
{
    if (trace[0] != '\0')
        strcat(trace, " ");
    strcat(trace, what);
}

class Base {
public:
    int id;
    Base(int i) : id(i) { note("Base"); }
    virtual ~Base() { note("~Base"); }
    virtual int value() const { return id; }
};

/* The Base(v * 10) below is never used when Bottom builds the object, because
   the most derived class initialises a virtual base. That is the point of the test. */
class Left : public virtual Base {
public:
    int l;
    Left(int v) : Base(v * 10), l(v) { note("Left"); }
    virtual ~Left() { note("~Left"); }
    virtual int value() const { return Base::value() + l; }
};

class Right : public virtual Base {
public:
    int r;
    Right(int v) : Base(v * 100), r(v) { note("Right"); }
    virtual ~Right() { note("~Right"); }
    virtual int value() const { return Base::value() * 2 + r; }
};

class Bottom : public Left, public Right {
public:
    Bottom(int v) : Base(v), Left(v + 1), Right(v + 2) { note("Bottom"); }
    virtual ~Bottom() { note("~Bottom"); }
    virtual int value() const { return Left::value() + Right::value(); }
};

static void expect_text(const char *name, const char *got, const char *want)
{
    int same = strcmp(got, want) == 0;
    printf("%-22s [%s]\n", name, got);
    if (!same) {
        printf("%-22s wanted [%s] BAD\n", "", want);
        fails++;
    }
}

static void expect_int(const char *name, long got, long want)
{
    printf("%-22s got %ld want %ld %s\n", name, got, want, got == want ? "ok" : "BAD");
    if (got != want)
        fails++;
}

/* Sum of the values of n heap objects, each reached through a base pointer. */
static long heap_sum(int n)
{
    long total = 0;
    int i;
    Base *bp;
    for (i = 1; i <= n; i++) {
        bp = new Bottom(i);
        total += (long)bp->value();
        trace[0] = '\0';
        delete bp;
        if (i == 1)
            expect_text("delete one", trace, "~Bottom ~Right ~Left ~Base");
    }
    return total;
}

int main()
{
    int i;
    int count;
    long sum;
    Base *bp;
    Left *lp;
    Right *rp;
    Bottom *heap;
    Base *table[4];

    trace[0] = '\0';
    {
        Bottom b(3);
        expect_text("construct order", trace, "Base Left Right Bottom");
        trace[0] = '\0';

        expect_int("id via Base", (long)b.id, 3L);
        expect_int("l via Left", (long)b.l, 4L);
        expect_int("r via Right", (long)b.r, 5L);
        expect_int("Bottom::value", (long)b.value(), 18L);

        bp = &b;
        lp = &b;
        rp = &b;
        expect_int("value via Base*", (long)bp->value(), 18L);
        expect_int("value via Left*", (long)lp->value(), 18L);
        expect_int("value via Right*", (long)rp->value(), 18L);

        /* clearing the trace here leaves only the destructor calls for the block exit */
        trace[0] = '\0';
    }
    expect_text("destruct order", trace, "~Bottom ~Right ~Left ~Base");

    trace[0] = '\0';
    bp = new Bottom(2);
    expect_text("new order", trace, "Base Left Right Bottom");
    expect_int("new value", (long)bp->value(), 13L);
    trace[0] = '\0';
    delete bp;
    expect_text("delete order", trace, "~Bottom ~Right ~Left ~Base");

    sum = heap_sum(3);
    expect_int("heap sum 1..3", sum, 39L);

    /* the same diamond from a plain heap pointer, with the members read back */
    heap = new Bottom(6);
    expect_int("heap id", (long)heap->id, 6L);
    expect_int("heap l", (long)heap->l, 7L);
    expect_int("heap r", (long)heap->r, 8L);
    expect_int("heap value", (long)heap->value(), 33L);
    delete heap;

    /* a mixed table of bases, built in a loop and freed through the base pointers */
    count = 0;
    for (i = 0; i < 4; i++)
        table[i] = 0;
    for (i = 0; i < 4; i++) {
        if (i % 2 == 0)
            table[i] = new Bottom(i + 1);
        else
            table[i] = new Left(i);
        count++;
    }
    sum = 0;
    for (i = 0; i < 4; i++)
        sum += (long)table[i]->value();
    /* Bottom(1) gives 8, Left(1) gives 10 + 1, Bottom(3) gives 18, Left(3) gives 30 + 3 */
    expect_int("mixed table sum", sum, 70L);
    for (i = 0; i < 4; i++)
        delete table[i];
    expect_int("table count", (long)count, 4L);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
