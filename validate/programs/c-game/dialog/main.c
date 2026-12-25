/* corpus: menu and dialog layout engine with nested box widgets, hit testing, focus cycling and an event ring buffer
   exercises: recursive struct walks, function pointers in struct fields, enum switch with default,
              bit-field alignment, ring buffer index arithmetic with modulo, pointer arrays as out-parameters
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "dialog.h"

#define NRAND 500

struct app {
    int presses, result;
};

static struct widget label, btn_a, btn_b, btn_c, hbox, root;
static struct widget *focus_order[8];
static int fails = 0;
static unsigned long rng_state = 1729UL;

static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) fails++;
    printf("%-26s got %ld want %ld %s\n", what, got, want, (got == want) ? "ok" : "BAD");
}

/* One callback for every button. The hint width tells the buttons apart. */
static void press(struct widget *self, void *ctx)
{
    struct app *a = (struct app *)ctx;
    a->presses++;
    a->result = (self->hint_w == 60);
}

static void build_tree(void)
{
    label.kind = W_LABEL; label.hint_w = 40; label.hint_h = 10;
    btn_a.kind = W_BUTTON; btn_a.hint_w = 30; btn_a.hint_h = 12; btn_a.on_press = press;
    btn_b.kind = W_BUTTON; btn_b.hint_w = 30; btn_b.hint_h = 12; btn_b.on_press = press;
    btn_c.kind = W_BUTTON; btn_c.hint_w = 60; btn_c.hint_h = 12; btn_c.on_press = press;
    btn_c.st.align = 1;
    hbox.kind = W_HBOX; hbox.st.pad = 1; hbox.st.gap = 4;
    hbox.nkids = 2; hbox.kids[0] = &btn_a; hbox.kids[1] = &btn_b;
    root.kind = W_VBOX; root.st.pad = 3; root.st.gap = 2;
    root.nkids = 3; root.kids[0] = &label; root.kids[1] = &hbox; root.kids[2] = &btn_c;
}

/* Hand values: a 66-wide row holds two 30-wide buttons with a gap of 4 and
   one pad of 1, and the 60-wide button is centred under it at x = 6. */
static void layout_tests(void)
{
    measure(&root);
    expect("root width", root.r.w, 72L);
    expect("root height", root.r.h, 46L);
    expect("hbox width", hbox.r.w, 66L);
    expect("hbox height", hbox.r.h, 14L);
    arrange(&root, 0, 0);
    expect("button a x", btn_a.r.x, 4L);
    expect("button b x", btn_b.r.x, 38L);
    expect("button c x (centred)", btn_c.r.x, 6L);
    expect("button c y", btn_c.r.y, 31L);
    expect("hit inside b", (hit_test(&root, 40, 20) == &btn_b), 1L);
    expect("hit on root edge", (hit_test(&root, 0, 0) == &root), 1L);
    expect("miss outside", (hit_test(&root, 100, 100) == 0), 1L);
}

static void focus_tests(void)
{
    struct event e;
    struct app app;
    int focus = 0, i, n;
    app.presses = app.result = 0;
    n = focus_list(&root, focus_order, 8);
    expect("focusable buttons", (long)n, 3L);
    e.arg = 0;
    for (i = 0; i < 4; i++) {
        e.type = EV_NEXT;
        dispatch(focus_order, n, &focus, &e, &app);
    }
    expect("four Tabs focus", (long)focus, 1L);
    e.type = EV_PREV;
    dispatch(focus_order, n, &focus, &e, &app);
    e.type = EV_PREV;
    dispatch(focus_order, n, &focus, &e, &app);
    e.type = EV_ENTER;
    expect("enter on last button", (long)dispatch(focus_order, n, &focus, &e, &app), 1L);
    expect("callback result", (long)app.result, 1L);
    expect("callback presses", (long)app.presses, 1L);
}

static void queue_tests(void)
{
    struct queue q;
    struct event e;
    int i, ok = 1;
    q.head = q.count = q.dropped = 0;
    for (i = 0; i < 20; i++) q_push(&q, EV_NEXT, i);
    expect("queue full", (long)q.count, (long)QSIZE);
    expect("queue dropped", (long)q.dropped, 4L);
    for (i = 0; i < QSIZE; i++) {
        q_pop(&q, &e);
        if (e.arg != i) ok = 0;
    }
    expect("fifo order", (long)ok, 1L);
}

/* Random events with pops interleaved. Every Enter that reaches a button
   must run its callback exactly once. */
static void session(void)
{
    struct queue q;
    struct event e;
    struct app app;
    int focus = 0, t, n, handled = 0, pressed = 0;
    app.presses = app.result = 0;
    n = focus_list(&root, focus_order, 8);
    q.head = q.count = q.dropped = 0;
    for (t = 0; t < NRAND; t++) {
        q_push(&q, (enum evtype)next_rand(4L), 0);
        if (q.count > 0 && next_rand(2L) == 0L) {
            q_pop(&q, &e);
            pressed += (e.type == EV_ENTER);
            handled += dispatch(focus_order, n, &focus, &e, &app);
        }
    }
    while (q_pop(&q, &e)) handled += dispatch(focus_order, n, &focus, &e, &app);
    printf("session: %d enters, %d presses, %d dropped\n", pressed, app.presses, q.dropped);
    expect("presses match handled", (long)(app.presses != handled), 0L);
}

int main(void)
{
    build_tree();
    layout_tests();
    focus_tests();
    queue_tests();
    session();
    if (fails == 0) {
        printf("dialog: all checks passed\n");
        return 0;
    }
    printf("dialog: %d check(s) FAILED\n", fails);
    return 1;
}
