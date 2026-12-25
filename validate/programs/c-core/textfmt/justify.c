#include "fmt.h"

#define MAXWORDS 200

/* Words are kept as pointers into the caller's text, not as copies */
static const char *wstart[MAXWORDS];
static int wlen[MAXWORDS];

static int tokenize(const char *text)
{
    const char *p = text;
    int n = 0;

    for (;;) {
        while (*p == ' ' || *p == '\n')
            p++;
        if (*p == '\0')
            break;
        if (n >= MAXWORDS)
            return -1;
        wstart[n] = p;
        while (*p != '\0' && *p != ' ' && *p != '\n')
            p++;
        wlen[n] = (int)(p - wstart[n]);
        n++;
    }
    return n;
}

static int emit(char *out, long cap, long *olen, int c)
{
    if (*olen + 1 >= cap)
        return -1;
    out[*olen] = (char)c;
    (*olen)++;
    return 0;
}

/* Writes words first..last as one line. A justified line spreads the
   spare room over its gaps; the first (spare mod gaps) gaps get one extra
   space, so the gaps differ by at most one. */
static int emit_line(char *out, long cap, long *olen, int first, int last,
                     int width, int justified)
{
    int k, j, n, gaps = last - first, sumletters = 0;
    int base = 1, extra = 0, spaces;

    for (k = first; k <= last; k++)
        sumletters += wlen[k];
    if (justified && gaps > 0) {
        spaces = width - sumletters;
        base = spaces / gaps;
        extra = spaces % gaps;
    }
    for (k = first; k <= last; k++) {
        for (j = 0; j < wlen[k]; j++) {
            if (emit(out, cap, olen, wstart[k][j]) < 0)
                return -1;
        }
        if (k < last) {
            n = justified ? base + ((k - first) < extra ? 1 : 0) : 1;
            while (n-- > 0) {
                if (emit(out, cap, olen, ' ') < 0)
                    return -1;
            }
        }
    }
    return emit(out, cap, olen, '\n');
}

int justify(const char *text, int width, char *out, long cap)
{
    int nw, i = 0, first, last, used, lines = 0;
    long olen = 0L;

    nw = tokenize(text);
    if (nw < 0)
        return -1;
    while (i < nw) {
        first = i;
        used = wlen[i];
        if (used > width)
            return -1;
        while (i + 1 < nw && used + 1 + wlen[i + 1] <= width) {
            i++;
            used += 1 + wlen[i];
        }
        last = i;
        /* the final line of the text is left alone */
        if (emit_line(out, cap, &olen, first, last, width, last + 1 < nw) < 0)
            return -1;
        lines++;
        i++;
    }
    if (cap > 0)
        out[olen] = '\0';
    return lines;
}
