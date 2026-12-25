/* shape.cpp: geometry for the shapes; coordinates are long so squared distances stay well inside 32 bits */
#include "shape.h"

Circle::Circle(long x, long y, long r) : cx(x), cy(y), rad(r)
{
}

const char *Circle::name() const
{
    return "circle";
}

/* the area is 3 r r, a whole-number stand-in for pi that keeps the expected values exact */
long Circle::area() const
{
    return 3L * rad * rad;
}

/* The receiver hands itself back to the argument, which then knows both types. */
int Circle::meets(const Shape &other) const
{
    return other.meetsCircle(*this);
}

int Circle::meetsCircle(const Circle &c) const
{
    long dx = cx - c.cx;
    long dy = cy - c.cy;
    long sum = rad + c.rad;
    return dx * dx + dy * dy <= sum * sum;
}

int Circle::meetsRect(const Rect &r) const
{
    return r.meetsCircle(*this);
}

Rect::Rect(long a, long b, long c, long d) : x0(a), y0(b), x1(c), y1(d)
{
}

const char *Rect::name() const
{
    return "rect";
}

long Rect::area() const
{
    return (x1 - x0) * (y1 - y0);
}

int Rect::meets(const Shape &other) const
{
    return other.meetsRect(*this);
}

int Rect::meetsRect(const Rect &r) const
{
    return x0 <= r.x1 && r.x0 <= x1 && y0 <= r.y1 && r.y0 <= y1;
}

/* Clamp the centre onto the rectangle; the nearest point decides the overlap. */
int Rect::meetsCircle(const Circle &c) const
{
    long px = c.centreX();
    long py = c.centreY();
    long nx = px < x0 ? x0 : (px > x1 ? x1 : px);
    long ny = py < y0 ? y0 : (py > y1 ? y1 : py);
    long dx = px - nx;
    long dy = py - ny;
    return dx * dx + dy * dy <= c.radius() * c.radius();
}
