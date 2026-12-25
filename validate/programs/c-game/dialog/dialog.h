/* Widget boxes measured bottom-up and placed top-down; ring-buffer event queue. */
#ifndef DIALOG_H
#define DIALOG_H

#define MAXKIDS 6
#define QSIZE 16

enum wkind { W_LABEL, W_BUTTON, W_VBOX, W_HBOX };
enum evtype { EV_NEXT, EV_PREV, EV_ENTER, EV_ESC };

struct rect { int x, y, w, h; };
struct style { int pad, gap; unsigned int align : 2; };  /* align: 0 start, 1 middle, 2 end */

struct widget;
typedef void (*press_fn)(struct widget *self, void *ctx);

struct widget {
    enum wkind kind;
    int hint_w, hint_h;
    struct rect r;
    struct style st;
    press_fn on_press;
    int nkids;
    struct widget *kids[MAXKIDS];
};

struct event { enum evtype type; int arg; };
struct queue { struct event slot[QSIZE]; int head, count, dropped; };

void measure(struct widget *w);
void arrange(struct widget *w, int x, int y);
struct widget *hit_test(struct widget *w, int px, int py);
int focus_list(struct widget *w, struct widget **out, int max);
int q_push(struct queue *q, enum evtype t, int arg);
int q_pop(struct queue *q, struct event *e);
int dispatch(struct widget **list, int nfocus, int *focus, const struct event *e, void *ctx);

#endif
