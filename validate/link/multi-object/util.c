/* link case: a second object with its own static of the same name */
static int hidden = 9;
long shared_total = 0L;

long util_total(int n)
{
    int i;
    long t = 0L;
    for (i = 0; i < n; i++) { t += (long)hidden * (long)i; shared_total += 1L; }
    return t;
}
