#include <string.h>
#include "rx.h"

/* Length of the atom at the start of re: one character, a backslash
   pair, or a whole bracket class. An unterminated '[' is a literal. */
static int atom_len(const char *re)
{
    int i = 1;

    if (re[0] == '\\' && re[1] != '\0')
        return 2;
    if (re[0] != '[')
        return 1;
    if (re[i] == '^')
        i++;
    if (re[i] == ']')
        i++;
    while (re[i] != '\0' && re[i] != ']') {
        if (re[i] == '\\' && re[i + 1] != '\0')
            i += 2;
        else
            i++;
    }
    return re[i] == ']' ? i + 1 : 1;
}

static int is_digit(int c)
{
    return c >= '0' && c <= '9';
}

static int is_word(int c)
{
    return is_digit(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
           || c == '_';
}

static int escape_match(int e, int c)
{
    switch (e) {
    case 'd': return is_digit(c);
    case 'D': return !is_digit(c);
    case 'w': return is_word(c);
    case 'W': return !is_word(c);
    case 's': return c == ' ' || c == '\t';
    default:  return e == c;
    }
}

/* alen is the index of the closing bracket plus one, so the class body
   runs from index 1 up to alen - 2, with an optional '^' first. */
static int class_match(const char *re, int alen, int c)
{
    int i = 1, neg = 0, hit = 0, last = alen - 1;

    if (re[i] == '^') {
        neg = 1;
        i++;
    }
    while (i < last) {
        if (re[i] == '\\' && i + 1 < last) {
            hit = hit || c == re[i + 1];
            i += 2;
        } else if (i + 2 < last && re[i + 1] == '-') {
            hit = hit || (c >= re[i] && c <= re[i + 2]);
            i += 3;
        } else {
            hit = hit || c == re[i];
            i++;
        }
    }
    return hit != neg;
}

static int atom_match(const char *re, int alen, int c)
{
    if (re[0] == '.')
        return 1;
    if (re[0] == '\\' && alen == 2)
        return escape_match(re[1], c);
    if (re[0] == '[' && alen > 1)
        return class_match(re, alen, c);
    return re[0] == c;
}

static const char *match_seq(const char *re, const char *s, const char *send);

/* Greedy repeat: take as many as possible, then give back one at a time */
static const char *match_repeat(const char *atom, int alen, const char *rest,
                                const char *s, const char *send,
                                long min, long max)
{
    long n = 0, k;
    const char *r;

    while (n < max && s + n < send && atom_match(atom, alen, (unsigned char)s[n]))
        n++;
    for (k = n; k >= min; k--) {
        r = match_seq(rest, s + k, send);
        if (r != NULL)
            return r;
    }
    return NULL;
}

/* Returns the end of the match of re starting at s, or NULL */
static const char *match_seq(const char *re, const char *s, const char *send)
{
    int alen;
    char q;

    if (re[0] == '\0')
        return s;
    if (re[0] == '$' && re[1] == '\0')
        return s == send ? s : NULL;
    alen = atom_len(re);
    q = re[alen];
    if (q == '*')
        return match_repeat(re, alen, re + alen + 1, s, send, 0L, 1000000L);
    if (q == '+')
        return match_repeat(re, alen, re + alen + 1, s, send, 1L, 1000000L);
    if (q == '?')
        return match_repeat(re, alen, re + alen + 1, s, send, 0L, 1L);
    if (s < send && atom_match(re, alen, (unsigned char)*s))
        return match_seq(re + alen, s + 1, send);
    return NULL;
}

int rx_search(const char *re, const char *text, long from,
              long *mstart, long *mend)
{
    long len = (long)strlen(text);
    long pos;
    int anchored = re[0] == '^';
    const char *pat = anchored ? re + 1 : re;
    const char *e;

    for (pos = from; pos <= len; pos++) {
        if (anchored && pos != 0)
            break;
        e = match_seq(pat, text + pos, text + len);
        if (e != NULL) {
            *mstart = pos;
            *mend = (long)(e - text);
            return 1;
        }
    }
    return 0;
}
