#include "dialog.h"

/* Bottom-up pass: a box is as large as its children plus gaps and padding. */
void measure(struct widget *w)
{
    int i, sum = 0, best = 0, along, across, vert = (w->kind == W_VBOX);
    if (w->kind == W_LABEL || w->kind == W_BUTTON) {
        w->r.w = w->hint_w;
        w->r.h = w->hint_h;
        return;
    }
    for (i = 0; i < w->nkids; i++) {
        measure(w->kids[i]);
        along = vert ? w->kids[i]->r.h : w->kids[i]->r.w;
        across = vert ? w->kids[i]->r.w : w->kids[i]->r.h;
        sum += along;
        if (across > best) best = across;
    }
    if (w->nkids > 1) sum += w->st.gap * (w->nkids - 1);
    w->r.w = (vert ? best : sum) + 2 * w->st.pad;
    w->r.h = (vert ? sum : best) + 2 * w->st.pad;
}

/* Top-down pass: children follow the main axis with gaps, and sit on the
   cross axis according to their own align field. */
void arrange(struct widget *w, int x, int y)
{
    int i, cx = x + w->st.pad, cy = y + w->st.pad;
    int cw = w->r.w - 2 * w->st.pad, ch = w->r.h - 2 * w->st.pad;
    struct widget *k;
    w->r.x = x;
    w->r.y = y;
    for (i = 0; i < w->nkids; i++) {
        k = w->kids[i];
        if (w->kind == W_VBOX) {
            arrange(k, cx + ((cw - k->r.w) * (int)k->st.align) / 2, cy);
            cy += k->r.h + w->st.gap;
        } else {
            arrange(k, cx, cy + ((ch - k->r.h) * (int)k->st.align) / 2);
            cx += k->r.w + w->st.gap;
        }
    }
}

/* Deepest widget under the point, or NULL when the point is outside w. */
struct widget *hit_test(struct widget *w, int px, int py)
{
    int i;
    struct widget *h;
    if (px < w->r.x || py < w->r.y || px >= w->r.x + w->r.w || py >= w->r.y + w->r.h) return 0;
    for (i = 0; i < w->nkids; i++) {
        h = hit_test(w->kids[i], px, py);
        if (h) return h;
    }
    return w;
}

/* Buttons in tree order, depth first. This is the Tab order. */
int focus_list(struct widget *w, struct widget **out, int max)
{
    int i, n = 0;
    if (w->kind == W_BUTTON) {
        if (max > 0) out[0] = w;
        return 1;
    }
    for (i = 0; i < w->nkids; i++) n += focus_list(w->kids[i], out + n, max - n);
    return n;
}
