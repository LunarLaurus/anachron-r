/* corpus: string class with a reference counted representation and copy on write
   exercises: nested private struct, static class members, shared state behind pointers, new and delete of arrays and objects, copy and assignment operators, destructor timing in a scope
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

class Str {
    struct Rep {
        int refs;
        int len;
        char *text;
    };
    Rep *rep;
    static int reps_live;
    static int copies_made;

    static Rep *make(const char *s, int n);
    void release();
    void detach();
public:
    Str();
    Str(const char *s);
    Str(const Str &o);
    ~Str();
    Str &operator=(const Str &o);
    int length() const { return rep->len; }
    int shares() const { return rep->refs; }
    const char *c_str() const { return rep->text; }
    char get(int i) const { return rep->text[i]; }
    void set(int i, char c);
    Str &append(const Str &o);
    int equals(const Str &o) const { return strcmp(rep->text, o.rep->text) == 0; }
    static int live() { return reps_live; }
    static int copies() { return copies_made; }
};

int Str::reps_live = 0;
int Str::copies_made = 0;

Str::Rep *Str::make(const char *s, int n)
{
    Rep *r = new Rep;
    r->refs = 1;
    r->len = n;
    r->text = new char[n + 1];
    memcpy(r->text, s, n);
    r->text[n] = '\0';
    reps_live++;
    return r;
}

/* Drop one share; the last holder frees the text and the header. */
void Str::release()
{
    if (--rep->refs == 0) {
        delete[] rep->text;
        delete rep;
        reps_live--;
    }
}

/* Give this object its own copy before a write, if anyone else shares the text. */
void Str::detach()
{
    Rep *old;
    if (rep->refs > 1) {
        old = rep;
        rep = make(old->text, old->len);
        old->refs--;
        copies_made++;
    }
}

Str::Str() : rep(make("", 0))
{
}

Str::Str(const char *s) : rep(make(s, (int)strlen(s)))
{
}

Str::Str(const Str &o) : rep(o.rep)
{
    rep->refs++;
}

Str::~Str()
{
    release();
}

Str &Str::operator=(const Str &o)
{
    /* the count goes up before the old share is dropped, so self assignment is safe */
    if (o.rep != rep) {
        o.rep->refs++;
        release();
        rep = o.rep;
    }
    return *this;
}

void Str::set(int i, char c)
{
    if (i < 0 || i >= rep->len)
        return;
    detach();
    rep->text[i] = c;
}

/* Append always builds a new text, so the bytes are copied before any share is dropped. */
Str &Str::append(const Str &o)
{
    int n = rep->len + o.rep->len;
    char *buf = new char[n + 1];
    memcpy(buf, rep->text, rep->len);
    memcpy(buf + rep->len, o.rep->text, o.rep->len);
    buf[n] = '\0';
    release();
    rep = new Rep;
    rep->refs = 1;
    rep->len = n;
    rep->text = buf;
    reps_live++;
    return *this;
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-22s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

static void check_text(const char *what, const char *got, const char *want)
{
    printf("%-22s %s\n", what, got);
    if (strcmp(got, want) != 0) {
        printf("%-22s wanted %s  BAD\n", "", want);
        fails++;
    }
}

static const char *parts[4] = { "one", "two", "three", "four" };

int main()
{
    int i;
    int before;
    int lives;
    int e_count;
    long base_live;
    Str a("alpha");
    Str b = a;

    check("shares after copy", a.shares(), 2);
    check("live reps", Str::live(), 1);
    b.set(0, 'A');
    check("shares after set", a.shares(), 1);
    check("copies after set", Str::copies(), 1);
    check_text("a", a.c_str(), "alpha");
    check_text("b", b.c_str(), "Alpha");
    check("live after set", Str::live(), 2);

    {
        Str c;
        check("live with empty", Str::live(), 3);
        c = a;
        check("live after assign", Str::live(), 2);
        check("shares a with c", a.shares(), 2);
        c.append(b);
        check_text("c", c.c_str(), "alphaAlpha");
        check("shares a after append", a.shares(), 1);
        check("live in scope", Str::live(), 3);
        check("copies unchanged", Str::copies(), 1);
    }
    check("live after scope", Str::live(), 2);

    a.append(a);
    check_text("a self append", a.c_str(), "alphaalpha");
    check("live after self", Str::live(), 2);

    /* writing into a shared string copies it once, then later writes are free */
    Str s("0000000000");
    Str t = s;
    before = Str::copies();
    for (i = 0; i < 10; i++)
        t.set(i, (char)('a' + i));
    check("copies in loop", (long)(Str::copies() - before), 1L);
    check_text("t", t.c_str(), "abcdefghij");
    check_text("s", s.c_str(), "0000000000");
    check("s shares", s.shares(), 1);

    Str u("abcdefghij");
    check("equal to t", u.equals(t), 1);
    check("unequal to s", u.equals(s), 0);

    /* a heap array of strings, joined in order, then freed */
    base_live = (long)Str::live();
    Str *words[4];
    Str joined("");
    for (i = 0; i < 4; i++)
        words[i] = new Str(parts[i]);
    check("live with words", (long)Str::live() - base_live, 5L);
    for (i = 0; i < 4; i++)
        joined.append(*words[i]);
    check_text("joined", joined.c_str(), "onetwothreefour");
    check("joined length", joined.length(), 15);
    e_count = 0;
    for (i = 0; i < joined.length(); i++)
        if (joined.get(i) == 'e')
            e_count++;
    check("letter e count", e_count, 3);
    for (i = 0; i < 4; i++)
        delete words[i];
    check("live after delete", (long)Str::live() - base_live, 1L);

    lives = Str::live();
    check("live total", lives, 6);
    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
