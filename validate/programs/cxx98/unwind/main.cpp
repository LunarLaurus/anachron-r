/* corpus: exceptions thrown through nested calls, a loop and a constructor, with a trace of every destructor run
   exercises: stack unwinding across several frames, destructors of partly built objects, rethrow with throw, goto-based cleanup on the normal path
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <stdexcept>
#include <string>
#include <memory>

static int g_live = 0;

/* each guard records its nesting level so the trace shows indentation */
class Guard {
public:
    explicit Guard(const char *name) : name_(name), level_(++g_live) {
        Indent();
        printf("enter %s\n", name_);
    }
    ~Guard() {
        Indent();
        printf("leave %s\n", name_);
        --g_live;
    }
private:
    void Indent() const {
        int i;
        for (i = 1; i < level_; ++i) printf("  ");
    }
    Guard(const Guard &);
    Guard &operator=(const Guard &);
    const char *name_;
    int level_;
};

class ParseError : public std::runtime_error {
public:
    ParseError(const std::string &msg, int pos) : std::runtime_error(msg), pos_(pos) {}
    int Pos() const { return pos_; }
private:
    int pos_;
};

/* second member is built and then the body throws, so both members are destroyed in reverse order */
class Pair {
public:
    Pair(const char *a, const char *b, bool fail) : first_(a), second_(b) {
        printf("pair body\n");
        if (fail) throw std::runtime_error("pair refused");
        printf("pair ok\n");
    }
private:
    Guard first_;
    Guard second_;
};

static void Level3(int n) {
    Guard g("level3");
    std::auto_ptr<Guard> owned(new Guard("owned by level3"));
    if (n == 2) throw ParseError("iteration rejected", n);
    printf("level3 accepted %d\n", n);
}

static void Level2(int n) {
    Guard g("level2");
    int i;
    try {
        for (i = 0; i <= n; ++i) {
            Guard body("loop body");
            Level3(i);
        }
    } catch (const std::exception &e) {
        printf("level2 saw: %s, rethrowing\n", e.what());
        throw;
    }
}

static void Level1(int n) {
    Guard g("level1");
    Level2(n);
    printf("level1 not reached\n");
}

/* goto cleanup: each exit path releases exactly what it has acquired */
static int Acquire(int n) {
    Guard *a = 0;
    Guard *b = 0;
    int rc = 0;
    if (n < 0) { rc = -1; goto done; }
    a = new Guard("resource a");
    if (n == 0) { rc = -2; goto done; }
    b = new Guard("resource b");
    rc = n * 10;
done:
    delete b;
    delete a;
    return rc;
}

int main() {
    int code;
    printf("case 1: constructor body throws\n");
    try {
        Pair p("left", "right", true);
        printf("case 1 not reached\n");
    } catch (const std::runtime_error &e) {
        printf("caught: %s\n", e.what());
    }
    printf("live after case 1: %d\n", g_live);

    printf("case 2: throw from a loop three calls deep\n");
    try {
        Level1(4);
    } catch (const ParseError &e) {
        printf("caught ParseError at %d: %s\n", e.Pos(), e.what());
    }
    printf("live after case 2: %d\n", g_live);

    printf("case 3: goto cleanup\n");
    code = Acquire(-5);
    printf("n=-5 gives %d\n", code);
    code = Acquire(0);
    printf("n=0 gives %d\n", code);
    code = Acquire(3);
    printf("n=3 gives %d\n", code);
    printf("live after case 3: %d\n", g_live);

    printf("case 4: catch all after an uncaught type\n");
    try {
        try {
            throw ParseError("inner", 7);
        } catch (const std::logic_error &) {
            printf("wrong handler\n");
        }
    } catch (...) {
        printf("catch-all took it\n");
    }

    int failures = 0;
    if (g_live != 0) ++failures;
    if (code != 30) ++failures;
    printf("%s\n", failures ? "unwinding checks FAILED" : "unwinding checks passed");
    return failures ? 1 : 0;
}
