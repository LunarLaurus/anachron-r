/* corpus: a widget that is both drawable and clickable, reached through either base pointer
   exercises: multiple inheritance with two vtables, this-pointer adjustment on calls through the second base, pointer conversions between bases, C-style downcasts, arrays of base pointers
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

#define CW 20
#define CH 6

/* A character grid the drawables paint into; the row terminator keeps printing simple. */
class Canvas {
    char cell[CH][CW + 1];
public:
    Canvas()
    {
        int r;
        int c;
        for (r = 0; r < CH; r++) {
            for (c = 0; c < CW; c++)
                cell[r][c] = ' ';
            cell[r][CW] = '\0';
        }
    }
    void put(int x, int y, char ch)
    {
        if (x >= 0 && x < CW && y >= 0 && y < CH)
            cell[y][x] = ch;
    }
    char at(int x, int y) const { return cell[y][x]; }
    void print() const
    {
        int r;
        for (r = 0; r < CH; r++)
            printf("|%s|\n", cell[r]);
    }
};

class Drawable {
public:
    virtual ~Drawable() {}
    virtual void draw(Canvas &c) const = 0;
};

class Clickable {
protected:
    int clicks;
public:
    Clickable() : clicks(0) {}
    virtual ~Clickable() {}
    /* returns non-zero when the point lands on this object */
    virtual int click(int x, int y) = 0;
    int count() const { return clicks; }
};

class Widget : public Drawable, public Clickable {
protected:
    int x0;
    int y0;
    int w;
    int h;
    char glyph;
public:
    Widget(int x, int y, int ww, int hh, char g) : x0(x), y0(y), w(ww), h(hh), glyph(g) {}
    virtual ~Widget() {}
    void draw(Canvas &c) const;
    int click(int x, int y);
    int inside(int x, int y) const { return x >= x0 && x < x0 + w && y >= y0 && y < y0 + h; }
};

void Widget::draw(Canvas &c) const
{
    int r;
    int col;
    for (r = y0; r < y0 + h; r++)
        for (col = x0; col < x0 + w; col++)
            c.put(col, r, glyph);
}

int Widget::click(int x, int y)
{
    if (!inside(x, y))
        return 0;
    clicks++;
    return 1;
}

/* A button is a widget whose state flips on every click and shows as '*' when on. */
class Button : public Widget {
    int on;
public:
    Button(int x, int y, int ww, int hh, char g) : Widget(x, y, ww, hh, g), on(0) {}
    int click(int x, int y)
    {
        if (!Widget::click(x, y))
            return 0;
        on = !on;
        return 1;
    }
    void draw(Canvas &c) const;
    int state() const { return on; }
};

void Button::draw(Canvas &c) const
{
    Widget::draw(c);
    if (on) {
        int r;
        int col;
        for (r = y0 + 1; r < y0 + h - 1; r++)
            for (col = x0 + 1; col < x0 + w - 1; col++)
                c.put(col, r, '*');
    }
}

/* A label is only drawable: it has no base that could be clicked. */
class Label : public Drawable {
    int x;
    int y;
    const char *text;
public:
    Label(int xx, int yy, const char *t) : x(xx), y(yy), text(t) {}
    void draw(Canvas &c) const
    {
        int i;
        int n = (int)strlen(text);
        for (i = 0; i < n; i++)
            c.put(x + i, y, text[i]);
    }
};

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-18s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

/* Sends the point to each target in turn; returns the index of the one that took it. */
static int send_click(Clickable **targets, int n, int x, int y)
{
    int i;
    for (i = 0; i < n; i++)
        if (targets[i]->click(x, y))
            return i;
    return -1;
}

int main()
{
    Canvas canvas;
    Canvas after;
    Widget w1(1, 0, 4, 2, '#');
    Button b2(6, 0, 5, 3, 'B');
    Label tag(12, 4, "hi!");
    Drawable *drawn[3];
    Clickable *targets[2];
    Widget *wp;
    Button *bp;
    int i;
    int hit;

    /* the Clickable part of each widget sits at a non-zero offset, so these
       conversions move the pointer; the table entries must still reach the same object */
    targets[0] = &w1;
    targets[1] = &b2;
    drawn[0] = &w1;
    drawn[1] = &b2;
    drawn[2] = &tag;

    for (i = 0; i < 3; i++)
        drawn[i]->draw(canvas);
    printf("first draw\n");
    canvas.print();

    hit = send_click(targets, 2, 2, 1);
    check("hit for (2,1)", hit, 0);
    hit = send_click(targets, 2, 7, 1);
    check("hit for (7,1)", hit, 1);
    check("button state", b2.state(), 1);

    after = canvas;
    for (i = 0; i < 3; i++)
        drawn[i]->draw(after);
    printf("after one button click\n");
    after.print();
    check("star at (7,1)", after.at(7, 1) == '*', 1);

    hit = send_click(targets, 2, 7, 1);
    check("hit again (7,1)", hit, 1);
    check("button state off", b2.state(), 0);
    hit = send_click(targets, 2, 30, 30);
    check("miss (30,30)", hit, -1);

    check("w1 clicks", w1.count(), 1);
    check("b2 clicks", b2.count(), 2);

    /* a C-style downcast from the second base back to the full object */
    bp = (Button *)targets[1];
    check("downcast state", bp->state(), 0);
    wp = (Widget *)drawn[0];
    check("downcast clicks", wp->count(), 1);

    /* a drawable reached through its base still paints the same cells */
    check("cell (3,0) is #", canvas.at(3, 0) == '#', 1);
    check("cell (6,0) is B", canvas.at(6, 0) == 'B', 1);
    check("cell (12,4) is h", canvas.at(12, 4) == 'h', 1);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
