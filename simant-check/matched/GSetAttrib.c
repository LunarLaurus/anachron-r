extern unsigned char flags;
extern int first, second;
extern char third;

void __far GSetAttrib(int a, int b, int c)
{
    if ((flags & 1) && b == a)
        second = first = c;
    else {
        second = b;
        first = a;
    }
    third = (char)c;
}
