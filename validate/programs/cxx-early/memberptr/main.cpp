/* corpus: pointers to members and operator overloading, in the C++ of the early compilers (no templates, no exceptions)
   exercises: a pointer to a data member and to a member function called through an object and a pointer, operator
   overloads for addition, subtraction, comparison and subscript, a class with a static member counter
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>

class Vec {
public:
    Vec(long x, long y) : x_(x), y_(y) { count_++; }
    long x_, y_;
    long x() const { return x_; }
    long y() const { return y_; }
    Vec operator+(const Vec &o) const { return Vec(x_ + o.x_, y_ + o.y_); }
    Vec operator-(const Vec &o) const { return Vec(x_ - o.x_, y_ - o.y_); }
    int operator==(const Vec &o) const { return x_ == o.x_ && y_ == o.y_; }
    long operator[](int i) const { return i == 0 ? x_ : y_; }
    long scaled(long k) const { return (x_ + y_) * k; }
    static long count() { return count_; }
private:
    static long count_;
};

long Vec::count_ = 0L;

int main()
{
    long Vec::*px = &Vec::x_;
    long (Vec::*fn)(long) const = &Vec::scaled;
    Vec a(3L, 4L), b(10L, 20L);
    Vec *pa = &a;
    Vec c = a + b;
    Vec d = b - a;

    printf("member via object %ld\n", a.*px);
    printf("member via pointer %ld\n", pa->*px);
    printf("member fn %ld\n", (a.*fn)(5L));
    printf("member fn via pointer %ld\n", (pa->*fn)(2L));
    printf("sum %ld %ld\n", c.x(), c.y());
    printf("diff %ld %ld\n", d[0], d[1]);
    printf("equal %d %d\n", a == Vec(3L, 4L), a == b);
    printf("count %ld\n", Vec::count());
    return 0;
}
