/* corpus: small backtracking regular expression matcher with classes and repeats
   exercises: mutually recursive matchers, greedy repeats with give back,
   switch on escape letters, bit level flags via arithmetic on int, bracket
   class parsing with ranges and negation, pointer arithmetic on string ends,
   long counters for match positions
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "rx.h"

#define GENLEN 200

struct rxcase {
    const char *re;
    const char *text;
    int found;
    long start;
    long end;
};

static const struct rxcase cases[] = {
    { "ab*c", "xxabbbcyy", 1, 2L, 7L },
    { "a.c", "zzabcz", 1, 2L, 5L },
    { "^ab", "cab", 0, 0L, 0L },
    { "ab$", "xxab", 1, 2L, 4L },
    { "[0-9]+", "abc 2024 x", 1, 4L, 8L },
    { "[^a-z]", "abcD", 1, 3L, 4L },
    { "x\\d+y", "ax12y", 1, 1L, 5L },
    { "colou?r", "the color red", 1, 4L, 9L },
    { "colou?r", "colour", 1, 0L, 6L },
    { "[a-c]*d", "abcabc", 0, 0L, 0L },
    { "^$", "", 1, 0L, 0L },
    { "a*", "bbb", 1, 0L, 0L },
    { "\\.com", "x.com", 1, 1L, 5L },
    { "\\.com", "x com", 0, 0L, 0L },
    { "a(b", "xa(b", 1, 1L, 4L },
    { "[]x]+", "ab]x]y", 1, 2L, 5L },
    { "\\w+@\\w+", "mail bob@host now", 1, 5L, 13L }
};

static char gen[GENLEN + 1];
static int fails = 0;

static unsigned long lcg(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

static void run_cases(void)
{
    int i, n = (int)(sizeof cases / sizeof cases[0]);
    long s = 0L, e = 0L;
    int found;

    for (i = 0; i < n; i++) {
        found = rx_search(cases[i].re, cases[i].text, 0L, &s, &e);
        if (!found) {
            printf("%-14s no match in \"%s\"\n", cases[i].re, cases[i].text);
        } else {
            printf("%-14s match %ld..%ld \"%.*s\"\n", cases[i].re,
                   s, e, (int)(e - s), cases[i].text + s);
        }
        if (found != cases[i].found
            || (found && (s != cases[i].start || e != cases[i].end))) {
            printf("  FAIL, wanted %s %ld..%ld\n",
                   cases[i].found ? "match" : "no match",
                   cases[i].start, cases[i].end);
            fails++;
        }
    }
}

/* digits and letters and spaces, generated, so runs of digits vary */
static void make_text(void)
{
    unsigned long x = 29UL;
    int i;
    static const char alphabet[] = "ab 1234 c9  z";

    for (i = 0; i < GENLEN; i++) {
        x = lcg(x);
        gen[i] = alphabet[(x >> 4) % (sizeof alphabet - 1)];
    }
    gen[GENLEN] = '\0';
}

/* Counts digit runs by a direct scan, to check the matcher's walk */
static long digit_runs(const char *t)
{
    long n = 0;
    int in = 0;

    for (; *t != '\0'; t++) {
        if (*t >= '0' && *t <= '9') {
            if (!in)
                n++;
            in = 1;
        } else {
            in = 0;
        }
    }
    return n;
}

static void run_scan(void)
{
    long from = 0L, s, e, count = 0L, longest = 0L, total = 0L;

    while (rx_search("[0-9]+", gen, from, &s, &e)) {
        count++;
        total += e - s;
        if (e - s > longest)
            longest = e - s;
        from = e;
    }
    printf("text of %d characters: %ld digit runs, %ld digits, longest %ld\n",
           GENLEN, count, total, longest);
    if (count != digit_runs(gen)) {
        printf("  FAIL, scan counted %ld runs, direct count is %ld\n",
               count, digit_runs(gen));
        fails++;
    }
}

int main(void)
{
    make_text();
    run_cases();
    run_scan();
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
