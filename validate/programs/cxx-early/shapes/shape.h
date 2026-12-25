/* shape.h: shape classes whose overlap test is resolved by double dispatch */
#ifndef SHAPE_H
#define SHAPE_H

class Circle;
class Rect;

class Shape {
public:
    virtual ~Shape() {}
    virtual const char *name() const = 0;
    virtual long area() const = 0;
    /* the first dispatch picks the receiver's class; the second picks the argument's */
    virtual int meets(const Shape &other) const = 0;
    virtual int meetsCircle(const Circle &c) const = 0;
    virtual int meetsRect(const Rect &r) const = 0;
};

class Circle : public Shape {
    long cx, cy, rad;
public:
    Circle(long x, long y, long r);
    const char *name() const;
    long area() const;
    int meets(const Shape &other) const;
    int meetsCircle(const Circle &c) const;
    int meetsRect(const Rect &r) const;
    long centreX() const { return cx; }
    long centreY() const { return cy; }
    long radius() const { return rad; }
};

class Rect : public Shape {
    long x0, y0, x1, y1;
public:
    Rect(long a, long b, long c, long d);
    const char *name() const;
    long area() const;
    int meets(const Shape &other) const;
    int meetsCircle(const Circle &c) const;
    int meetsRect(const Rect &r) const;
};

#endif
