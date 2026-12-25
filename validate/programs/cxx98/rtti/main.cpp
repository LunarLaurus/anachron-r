/* corpus: shapes and widgets in a multiple inheritance hierarchy, probed with dynamic_cast and typeid
   exercises: cross casts between sibling bases, dynamic_cast to references that throw bad_cast, typeid equality on dynamic types, pointer adjustment for second bases
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <typeinfo>
#include <string>
#include <vector>

class Drawable {
public:
    Drawable() : drawn_(0) {}
    virtual ~Drawable() {}
    virtual int Layer() const = 0;
    void Paint() { ++drawn_; }
    int Drawn() const { return drawn_; }
private:
    int drawn_;
};

class Movable {
public:
    Movable() : x_(0), y_(0) {}
    virtual ~Movable() {}
    void MoveBy(int dx, int dy) { x_ += dx; y_ += dy; }
    int X() const { return x_; }
    int Y() const { return y_; }
private:
    int x_;
    int y_;
};

class Shape {
public:
    explicit Shape(int id) : id_(id) {}
    virtual ~Shape() {}
    virtual int Area() const = 0;
    int Id() const { return id_; }
private:
    int id_;
};

/* a plain shape with no drawing behaviour, so no Drawable base */
class Plain : public Shape {
public:
    explicit Plain(int id) : Shape(id) {}
    virtual int Area() const { return 0; }
};

class Box : public Shape, public Drawable {
public:
    Box(int id, int w, int h) : Shape(id), w_(w), h_(h) {}
    virtual int Area() const { return w_ * h_; }
    virtual int Layer() const { return 1; }
private:
    int w_;
    int h_;
};

class Circle : public Shape, public Drawable {
public:
    Circle(int id, int r) : Shape(id), r_(r) {}
    /* three times the square of the radius, a whole-number stand-in for pi */
    virtual int Area() const { return 3 * r_ * r_; }
    virtual int Layer() const { return 2; }
private:
    int r_;
};

class Tagged : public Box {
public:
    Tagged(int id, int w, int h, const char *tag) : Box(id, w, h), tag_(tag) {}
    const std::string &Tag() const { return tag_; }
    virtual int Layer() const { return 3; }
private:
    std::string tag_;
};

/* a movable sprite that is also drawn, but has no area of its own */
class Sprite : public Movable, public Drawable {
public:
    Sprite() {}
    virtual int Layer() const { return 4; }
};

/* combines a sprite with a shape, so the shape is a second base of the sprite */
class Badge : public Sprite, public Shape {
public:
    explicit Badge(int id) : Shape(id) {}
    virtual int Area() const { return 1; }
};

static Shape *MakeShape(int kind, int id) {
    switch (kind) {
    case 0: return new Box(id, 2, 3);
    case 1: return new Circle(id, 2);
    case 2: return new Tagged(id, 4, 5, "tagged");
    case 3: return new Badge(id);
    default: return new Plain(id);
    }
}

static int g_checks = 0;
static int g_bad = 0;

static void Check(const char *what, bool ok) {
    ++g_checks;
    printf("%-40s %s\n", what, ok ? "yes" : "NO");
    if (!ok) ++g_bad;
}

int main() {
    const int kKinds = 5;
    std::vector<Shape *> shapes;
    int k;
    for (k = 0; k < kKinds; ++k) shapes.push_back(MakeShape(k, 100 + k));

    int drawables = 0;
    int layerSum = 0;
    int areaSum = 0;
    int boxExact = 0;
    int i;
    for (i = 0; i < (int)shapes.size(); ++i) {
        Shape *s = shapes[i];
        areaSum += s->Area();
        /* cross cast from one base to a sibling base */
        Drawable *d = dynamic_cast<Drawable *>(s);
        if (d != 0) {
            d->Paint();
            ++drawables;
            layerSum += d->Layer();
        }
        if (typeid(*s) == typeid(Box)) ++boxExact;
        printf("shape %d area %d drawable %s\n", s->Id(), s->Area(), d ? "yes" : "no");
    }

    Check("four shapes are drawable", drawables == 4);
    Check("layers add to 10", layerSum == 10);
    Check("total area is 39", areaSum == 39);
    Check("exactly one plain Box", boxExact == 1);

    /* a tagged box is a box, but a box is not a tagged box */
    Tagged *tg = dynamic_cast<Tagged *>(shapes[2]);
    Box *asBox = dynamic_cast<Box *>(shapes[2]);
    Tagged *fromBox = dynamic_cast<Tagged *>(asBox);
    Check("downcast to Tagged succeeds", tg != 0 && tg->Tag() == "tagged");
    Check("Box pointer is the same object", fromBox == tg);
    Check("typeid differs for Tagged and Box", typeid(*shapes[2]) != typeid(Box));
    Check("typeid of Tagged is Tagged", typeid(*shapes[2]) == typeid(Tagged));
    Check("void pointers agree for Tagged", dynamic_cast<void *>(tg) == dynamic_cast<void *>(asBox));

    /* a failed downcast through a reference throws, through a pointer it gives null */
    bool threw = false;
    try {
        Drawable &dr = dynamic_cast<Drawable &>(*shapes[4]);
        dr.Paint();
    } catch (const std::bad_cast &) {
        threw = true;
    }
    Check("reference cast of Plain throws", threw);
    Check("pointer cast of Plain gives null", dynamic_cast<Drawable *>(shapes[4]) == 0);

    /* Badge reaches its Movable and Sprite parts through the movable base */
    Badge *badge = dynamic_cast<Badge *>(shapes[3]);
    Movable *mv = badge;
    mv->MoveBy(3, -2);
    Sprite *sp = dynamic_cast<Sprite *>(mv);
    Check("movable reaches sprite", sp != 0 && sp->X() == 3 && sp->Y() == -2);
    Check("badge is drawn as a sprite", sp != 0 && sp->Layer() == 4);

    int drawnTotal = 0;
    for (i = 0; i < (int)shapes.size(); ++i) {
        Drawable *d = dynamic_cast<Drawable *>(shapes[i]);
        if (d) drawnTotal += d->Drawn();
    }
    printf("paint count total %d\n", drawnTotal);
    Check("painted four times", drawnTotal == 4);

    for (i = 0; i < (int)shapes.size(); ++i) delete shapes[i];
    printf("%d of %d checks failed\n", g_bad, g_checks);
    return g_bad ? 1 : 0;
}
