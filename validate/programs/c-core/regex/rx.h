#ifndef RX_H
#define RX_H

/* A small backtracking matcher. Supported: literals, '.', the repeat
   operators *, + and ?, classes such as [a-z] and [^0-9], escapes \d \D
   \w \W \s and \x for any other x, a leading '^' and a trailing '$'.
   Parentheses and alternation are not supported. */

/* Searches text from index from. On success returns 1 and sets the
   half open match range [mstart, mend). Returns 0 when nothing matches. */
int rx_search(const char *re, const char *text, long from,
              long *mstart, long *mend);

#endif
