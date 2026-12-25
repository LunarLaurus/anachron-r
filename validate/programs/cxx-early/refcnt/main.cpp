/* corpus: reference counted handles, with a trace of when each object is created and freed
   exercises: intrusive reference counts, copy and assignment that share, by-value parameters that copy, a holder class with a handle member, destructor order at scope exit
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

/* The log is filled in only by constructors, destructors and resets of real objects. */
static char life[128];

static void note(char what, int id)
{
    char piece[4];
    piece[0] = what;
    piece[1] = (char)('0' + id);
    piece[2] = ' ';
    piece[3] = '\0';
    strcat(life, piece);
}

class Resource {
    int refs;
    int id;
    int payload[4];
public:
    Resource(int i) : refs(1), id(i)
    {
        int k;
        for (k = 0; k < 4; k++)
            payload[k] = i + k;
        note('n', id);
    }
    ~Resource() { note('f', id); }
    void retain() { refs++; }
    int release() { return --refs; }
    int refcount() const { return refs; }
    int sum() const { return payload[0] + payload[1] + payload[2] + payload[3]; }
    void bump() { payload[0]++; }
};

class Handle {
    Resource *p;
    void drop();
public:
    Handle() : p(0) {}
    Handle(const Handle &o) : p(o.p)
    {
        if (p)
            p->retain();
    }
    ~Handle() { drop(); }
    Handle &operator=(const Handle &o)
    {
        /* retain the new object before dropping the old, so a self assignment is safe */
        if (o.p)
            o.p->retain();
        drop();
        p = o.p;
        return *this;
    }
    /* takes ownership of r, which must have been made with one reference */
    void reset(Resource *r)
    {
        drop();
        p = r;
    }
    Resource *operator->() const { return p; }
    int use_count() const { return p ? p->refcount() : 0; }
};

void Handle::drop()
{
    if (p && p->release() == 0)
        delete p;
    p = 0;
}

/* a holder keeps a handle as a member and shows the handle's lifetime through its own */
class Holder {
public:
    Handle h;
    int tag;
    Holder(int t) : h(), tag(t) {}
};

static void make(Handle &out, int id)
{
    out.reset(new Resource(id));
}

/* by value: the argument is a copy, so the count is one higher while it lives */
static int count_inside(Handle h)
{
    return h.use_count();
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-22s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

int main()
{
    int seen;
    Holder hold(5);

    {
        Handle a;
        make(a, 1);
        hold.h = a;
        check("count with holder", a.use_count(), 2);

        seen = count_inside(a);
        check("count in argument", seen, 3);
        check("count after call", a.use_count(), 2);

        {
            Handle c;
            make(c, 2);
            c = a;
            check("log after assign", (long)(strcmp(life, "n1 n2 f2 ") == 0), 1L);
            check("count of a with c", a.use_count(), 3);
            a->bump();
            check("shared sum via c", c->sum(), 11);
        }
        check("count after block", a.use_count(), 2);

        {
            Handle x;
            Handle y;
            make(x, 3);
            y = x;
            check("count x,y", x.use_count(), 2);
            check("log inside block", (long)(strcmp(life, "n1 n2 f2 n3 ") == 0), 1L);
        }
        check("log after x,y", (long)(strcmp(life, "n1 n2 f2 n3 f3 ") == 0), 1L);

        hold.h.reset(0);
        check("count after reset", a.use_count(), 1);
    }

    printf("life: [%s]\n", life);
    check("final log matches", (long)(strcmp(life, "n1 n2 f2 n3 f3 f1 ") == 0), 1L);
    check("holder tag", hold.tag, 5L);
    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
