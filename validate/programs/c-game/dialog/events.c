#include "dialog.h"

/* Ring buffer. When full, the new event is counted as dropped and lost. */
int q_push(struct queue *q, enum evtype t, int arg)
{
    int tail = (q->head + q->count) % QSIZE;
    if (q->count == QSIZE) {
        q->dropped++;
        return 0;
    }
    q->slot[tail].type = t;
    q->slot[tail].arg = arg;
    q->count++;
    return 1;
}

int q_pop(struct queue *q, struct event *e)
{
    if (q->count == 0) return 0;
    *e = q->slot[q->head];
    q->head = (q->head + 1) % QSIZE;
    q->count--;
    return 1;
}

/* Focus cycles through the list. Enter presses the focused widget. */
int dispatch(struct widget **list, int nfocus, int *focus, const struct event *e, void *ctx)
{
    struct widget *w = list[*focus];
    switch (e->type) {
    case EV_NEXT:
        *focus = (*focus + 1) % nfocus;
        return 0;
    case EV_PREV:
        *focus = (*focus + nfocus - 1) % nfocus;
        return 0;
    case EV_ENTER:
        if (!w->on_press) return 0;
        w->on_press(w, ctx);
        return 1;
    default:
        return 0;
    }
}
