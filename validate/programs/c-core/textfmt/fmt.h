#ifndef FMT_H
#define FMT_H

/* A small printf replacement. Writes at most cap - 1 characters and always
   a terminating zero when cap is above zero. Returns the length the full
   output would have had, as snprintf does. Supports %d %ld %u %lu %x %lx
   %s %c and %%, with a field width and the '-' and '0' flags. */
int xformat(char *buf, long cap, const char *fmt, ...);

/* Greedy line filling with full justification of every line except the
   last. Words are separated by spaces or newlines. The lines, each ending
   in a newline, go to out. Returns the number of lines, or -1 when out is
   too small or a word is longer than width. */
int justify(const char *text, int width, char *out, long cap);

#endif
