/* corpus: tokenizer and recursive descent interpreter for a tiny let/print language, a class per syntax node
   exercises: class hierarchies with virtual eval and run, mutually recursive member functions, switch on operator characters, a tree freed by its root's destructor, error flags instead of exceptions
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

enum Kind { K_NUM, K_IDENT, K_OP, K_END, K_BAD };

struct Token {
    Kind kind;
    long value;
    char ch;
    char word[12];
};

/* Fills t with the next token; the source string is read in place. */
class Lexer {
    const char *src;
    int pos;
public:
    Lexer(const char *s) : src(s), pos(0) {}
    void next(Token &t)
    {
        char c;
        int n = 0;
        t.kind = K_END;
        t.value = 0L;
        t.ch = '\0';
        t.word[0] = '\0';
        while (src[pos] == ' ' || src[pos] == '\n')
            pos++;
        c = src[pos];
        if (c == '\0')
            return;
        if (c >= '0' && c <= '9') {
            t.kind = K_NUM;
            while (src[pos] >= '0' && src[pos] <= '9')
                t.value = t.value * 10L + (long)(src[pos++] - '0');
        } else if (c >= 'a' && c <= 'z') {
            t.kind = K_IDENT;
            while (src[pos] >= 'a' && src[pos] <= 'z') {
                if (n < 11)
                    t.word[n++] = src[pos];
                pos++;
            }
            t.word[n] = '\0';
        } else {
            t.kind = strchr("+-*/%()=;", c) ? K_OP : K_BAD;
            t.ch = c;
            pos++;
        }
    }
};

/* Variables and the first error seen; every node shares one Env. */
class Env {
public:
    long vars[26];
    int has[26];
    int error;
    const char *why;
    long out[16];
    int nout;
    Env() : error(0), why(""), nout(0) { int i; for (i = 0; i < 26; i++) vars[i] = 0L, has[i] = 0; }
    void fail(const char *msg) { if (!error) error = 1, why = msg; }
};

class Node {
public:
    virtual ~Node() {}
    virtual long eval(Env &env) const = 0;
};

class Num : public Node {
    long v;
public:
    Num(long x) : v(x) {}
    long eval(Env &) const { return v; }
};

class VarRef : public Node {
    int idx;
public:
    VarRef(int i) : idx(i) {}
    long eval(Env &env) const { return env.has[idx] ? env.vars[idx] : (env.fail("undefined variable"), 0L); }
};

/* Binary operators; the children are freed when the node is. */
class Bin : public Node {
    char op;
    Node *l;
    Node *r;
public:
    Bin(char o, Node *x, Node *y) : op(o), l(x), r(y) {}
    ~Bin() { delete l; delete r; }
    long eval(Env &env) const
    {
        long a = l->eval(env);
        long b = r->eval(env);
        if (env.error)
            return 0L;
        switch (op) {
        case '+': return a + b;
        case '-': return a - b;
        case '*': return a * b;
        case '/':
        case '%':
            if (b == 0L)
                return (env.fail("division by zero"), 0L);
            return op == '/' ? a / b : a % b;
        default:
            return (env.fail("bad operator"), 0L);
        }
    }
};

class Stmt {
public:
    virtual ~Stmt() {}
    virtual void run(Env &env) = 0;
};

class LetStmt : public Stmt {
    int idx;
    Node *e;
public:
    LetStmt(int i, Node *x) : idx(i), e(x) {}
    ~LetStmt() { delete e; }
    void run(Env &env) { long v = e->eval(env); if (!env.error) env.vars[idx] = v, env.has[idx] = 1; }
};

class PrintStmt : public Stmt {
    Node *e;
public:
    PrintStmt(Node *x) : e(x) {}
    ~PrintStmt() { delete e; }
    void run(Env &env) { long v = e->eval(env); if (!env.error) env.out[env.nout++] = v; }
};

class Parser {
    Lexer lex;
    Token tok;
    int failed;
    const char *why;
    void advance() { lex.next(tok); }
    void fail(const char *msg) { if (!failed) failed = 1, why = msg; }
    int is_op(char c) const { return tok.kind == K_OP && tok.ch == c; }
    void expect(char c) { if (is_op(c)) advance(); else fail("missing punctuation"); }
    Node *expr();
    Node *term();
    Node *factor();
public:
    Parser(const char *s) : lex(s), failed(0), why("") { advance(); }
    Stmt *statement();
    int ok() const { return !failed; }
    int at_end() const { return tok.kind == K_END; }
    const char *reason() const { return why; }
};

/* Each level asks the next one for its operands, which makes the grammar left-associative. */
Node *Parser::expr()
{
    Node *left = term();
    while (!failed && (is_op('+') || is_op('-'))) {
        char op = tok.ch;
        advance();
        left = new Bin(op, left, term());
    }
    return left;
}

Node *Parser::term()
{
    Node *left = factor();
    while (!failed && (is_op('*') || is_op('/') || is_op('%'))) {
        char op = tok.ch;
        advance();
        left = new Bin(op, left, factor());
    }
    return left;
}

/* Unary minus is written as 0 - operand, so no separate node class is needed. */
Node *Parser::factor()
{
    Node *n = 0;
    if (tok.kind == K_NUM) {
        n = new Num(tok.value);
        advance();
    } else if (tok.kind == K_IDENT && tok.word[1] == '\0') {
        n = new VarRef(tok.word[0] - 'a');
        advance();
    } else if (is_op('(')) {
        advance();
        n = expr();
        expect(')');
    } else if (is_op('-')) {
        advance();
        n = new Bin('-', new Num(0L), factor());
    } else {
        fail("unexpected token");
    }
    return n;
}

/* On a syntax error the partial tree is freed here, and 0 is returned. */
Stmt *Parser::statement()
{
    Node *e;
    int idx = 0;
    int is_let = tok.kind == K_IDENT && strcmp(tok.word, "let") == 0;
    if (tok.kind != K_IDENT || (!is_let && strcmp(tok.word, "print") != 0)) {
        fail("statement expected");
        return 0;
    }
    advance();
    if (is_let) {
        if (tok.kind != K_IDENT || tok.word[1] != '\0') {
            fail("variable name expected");
            return 0;
        }
        idx = tok.word[0] - 'a';
        advance();
        if (!is_op('=')) {
            fail("= expected");
            return 0;
        }
        advance();
    }
    e = expr();
    expect(';');
    if (!failed)
        return is_let ? (Stmt *)new LetStmt(idx, e) : (Stmt *)new PrintStmt(e);
    delete e;
    return 0;
}

/* Parses the whole source first, so a syntax error runs nothing. */
static int run_source(const char *src, Env &env)
{
    Parser p(src);
    Stmt *list[32];
    int n = 0;
    int i;
    while (p.ok() && !p.at_end() && n < 32) {
        Stmt *s = p.statement();
        if (!s)
            break;
        list[n++] = s;
    }
    if (!p.ok())
        printf("error: %s\n", p.reason());
    for (i = 0; p.ok() && i < n && !env.error; i++)
        list[i]->run(env);
    if (env.error)
        printf("error: %s\n", env.why);
    for (i = 0; i < n; i++)
        delete list[i];
    return p.ok() && !env.error ? 0 : 1;
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-18s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

static const char program[] =
    "let a = 6 * 7;\n"
    "print a;\n"
    "let b = (a - 2) / 4;\n"
    "print b;\n"
    "print -b + 3 * (b % 4);\n"
    "let c = a * a - b;\n"
    "print c;\n"
    "print 100 / b / 2;\n"
    "print 2 * 3 + 4 * 5 - 6 / 2;\n"
    "print (1 + 2) * (3 + 4) % 5;\n";

static const long want[7] = { 42L, 10L, -4L, 1754L, 5L, 23L, 1L };

int main()
{
    Env first, e1, e2, e3;
    int i;
    check("program status", run_source(program, first), 0L);
    check("print count", first.nout, 7L);
    for (i = 0; i < 7; i++)
        check("printed value", first.out[i], want[i]);
    check("divide status", run_source("print 1 / 0;", e1), 1L);
    check("syntax status", run_source("print (1 + ;", e2), 1L);
    check("undefined status", run_source("let q = z;", e3), 1L);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
