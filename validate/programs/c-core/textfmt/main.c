/* corpus: text justifier with a home made printf built on stdarg
   exercises: variadic functions with va_arg of int, long and unsigned types,
   width and zero padding, unsigned long division by a variable base, extra
   spaces spread over gaps with remainders, pointers into a shared text,
   comparison of the home printf against the library sprintf
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "fmt.h"

#define WIDTH 30
#define OUTCAP 2000

static const char text[] =
    "The formatter fills each line with as many words as the width allows, "
    "then spreads the spare room between the words so that every line but "
    "the last reaches the full measure. Short words and long words are both "
    "handled, and a single word wider than the measure is reported as an "
    "error rather than split across lines. The gaps on each line differ by "
    "at most one space, with the extra spaces going to the leftmost gaps "
    "first.";

static char out[OUTCAP];
static char line[WIDTH + 1];
static char scratch[120];
static char ref[120];
static int fails = 0;

static void expect(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

/* Compares the home printf with sprintf for one format and argument set */
static void same_as_library(const char *what, int got, int want_len)
{
    expect(got == want_len, what);
}

static void check_format(void)
{
    int n1, n2;

    n1 = xformat(scratch, (long)sizeof scratch,
                 "[%5d][%-5d][%05d][%d][%ld][%lu][%x][%lx]",
                 (int)42, (int)-7, (int)-42, (int)0,
                 (long)-1234567L, (unsigned long)4000000000UL,
                 (unsigned int)255, (unsigned long)0xbeefUL);
    n2 = sprintf(ref, "[%5d][%-5d][%05d][%d][%ld][%lu][%x][%lx]",
                 (int)42, (int)-7, (int)-42, (int)0,
                 (long)-1234567L, (unsigned long)4000000000UL,
                 (unsigned int)255, (unsigned long)0xbeefUL);
    expect(strcmp(scratch, ref) == 0, "numeric formats");
    same_as_library("numeric format length", n1, n2);
    printf("%s\n", scratch);

    n1 = xformat(scratch, (long)sizeof scratch, "<%-8s|%8s|%c%%>",
                 "left", "right", 'Q');
    n2 = sprintf(ref, "<%-8s|%8s|%c%%>", "left", "right", 'Q');
    expect(strcmp(scratch, ref) == 0, "string formats");
    same_as_library("string format length", n1, n2);
    printf("%s\n", scratch);

    /* a small buffer keeps the count but cuts the text */
    n1 = xformat(scratch, 6L, "%s", "truncated");
    expect(n1 == 9 && strcmp(scratch, "trunc") == 0, "truncation");
    printf("truncated to %d chars: %s (full length %d)\n",
           (int)strlen(scratch), scratch, n1);
}

/* Rebuilds the justified text with spaces removed, so the words can be
   compared with the original, whatever the spacing became */
static int same_words(const char *a, const char *b)
{
    while (*a != '\0' || *b != '\0') {
        while (*a == ' ' || *a == '\n')
            a++;
        while (*b == ' ' || *b == '\n')
            b++;
        if (*a != *b)
            return 0;
        if (*a == '\0')
            break;
        a++;
        b++;
    }
    return 1;
}

static void check_lines(int lines)
{
    const char *p = out;
    int line_no = 0, len;

    while (*p != '\0') {
        len = 0;
        while (p[len] != '\n' && p[len] != '\0')
            len++;
        line_no++;
        if (p[len] == '\n' && line_no < lines)
            expect(len == WIDTH, "justified line width");
        expect(len <= WIDTH, "line within width");
        p += len;
        if (*p == '\n')
            p++;
    }
    expect(line_no == lines, "line count");
}

static void show_lines(int lines)
{
    const char *p = out;
    int n = 0, len, k;

    for (k = 0; k < lines; k++) {
        len = 0;
        while (p[len] != '\n')
            len++;
        memcpy(line, p, (size_t)len);
        line[len] = '\0';
        xformat(scratch, (long)sizeof scratch, "|%-30s|%3d", line, len);
        printf("%s\n", scratch);
        p += len + 1;
        n++;
    }
}

int main(void)
{
    int lines;

    check_format();
    lines = justify(text, WIDTH, out, (long)OUTCAP);
    expect(lines > 0, "justify ran");
    show_lines(lines);
    check_lines(lines);
    expect(same_words(text, out), "same words in the same order");
    printf("%d lines of width %d, words preserved %s\n", lines, WIDTH,
           same_words(text, out) ? "yes" : "no");
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
