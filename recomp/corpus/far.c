extern unsigned char far *vram;
void __far __pascal blit(const unsigned char far *src, int x, int y, int w, int h)
{
    unsigned char far *d = vram + (long)y * 320 + x;
    int i;
    while (h--) { for (i = 0; i < w; i++) if (src[i]) d[i] = src[i]; src += w; d += 320; }
}
long mul(int a, long b) { return (long)a * b; }
int __huge *hp; int idx(long n) { return hp[n]; }
