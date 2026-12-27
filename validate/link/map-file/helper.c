/* link case: a second code module for the map */
static int weight = 3;
int helper_sum(int n)
{
    int i, t = 0;
    for (i = 1; i <= n; i++) t += i * weight;
    return t;
}
