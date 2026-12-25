/* corpus: growable pointer array and singly linked list over void pointers, with typed wrappers
   exercises: heap reallocation by doubling, function pointers as callbacks with a void context, casts from void pointers, delete[] of pointer arrays, list reversal through node pointers
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

class VecVoid {
    void **items;
    int count;
    int cap;
    void grow();
public:
    VecVoid() : items(0), count(0), cap(0) {}
    ~VecVoid() { delete[] items; }
    int size() const { return count; }
    void *at(int i) const { return items[i]; }
    void push(void *p);
    void insert(int pos, void *p);
    void *pop();
};

/* Capacity doubles, so n pushes cost O(n) copies in total. */
void VecVoid::grow()
{
    int newcap = cap == 0 ? 4 : cap * 2;
    void **nv = new void *[newcap];
    int i;
    for (i = 0; i < count; i++)
        nv[i] = items[i];
    delete[] items;
    items = nv;
    cap = newcap;
}

void VecVoid::push(void *p)
{
    if (count == cap)
        grow();
    items[count++] = p;
}

void VecVoid::insert(int pos, void *p)
{
    int i;
    if (pos < 0 || pos > count)
        return;
    if (count == cap)
        grow();
    for (i = count; i > pos; i--)
        items[i] = items[i - 1];
    items[pos] = p;
    count++;
}

void *VecVoid::pop()
{
    if (count == 0)
        return 0;
    return items[--count];
}

/* Typed wrapper: the vector owns its ints, so the destructor frees them. */
class IntVec {
    VecVoid v;
public:
    ~IntVec();
    int size() const { return v.size(); }
    void push(int x);
    void insert_at(int pos, int x);
    int get(int i) const { return *(int *)v.at(i); }
    int pop_value();
};

IntVec::~IntVec()
{
    int i;
    for (i = 0; i < v.size(); i++)
        delete (int *)v.at(i);
}

void IntVec::push(int x)
{
    int *p = new int(x);
    v.push(p);
}

void IntVec::insert_at(int pos, int x)
{
    int *p = new int(x);
    v.insert(pos, p);
}

int IntVec::pop_value()
{
    int *p = (int *)v.pop();
    int x = *p;
    delete p;
    return x;
}

class ListVoid {
    struct Node {
        void *item;
        Node *next;
    };
    Node *head;
    int count;
public:
    ListVoid() : head(0), count(0) {}
    ~ListVoid();
    int size() const { return count; }
    void push_front(void *p);
    void *pop_front();
    void reverse();
    void each(void (*fn)(void *item, void *ctx), void *ctx) const;
};

ListVoid::~ListVoid()
{
    while (head)
        pop_front();
}

void ListVoid::push_front(void *p)
{
    Node *n = new Node;
    n->item = p;
    n->next = head;
    head = n;
    count++;
}

void *ListVoid::pop_front()
{
    Node *n = head;
    void *p;
    if (!n)
        return 0;
    head = n->next;
    p = n->item;
    delete n;
    count--;
    return p;
}

/* Walks the list once, turning each next link around as it goes. */
void ListVoid::reverse()
{
    Node *prev = 0;
    Node *cur = head;
    Node *nx;
    while (cur) {
        nx = cur->next;
        cur->next = prev;
        prev = cur;
        cur = nx;
    }
    head = prev;
}

void ListVoid::each(void (*fn)(void *item, void *ctx), void *ctx) const
{
    Node *n;
    for (n = head; n; n = n->next)
        fn(n->item, ctx);
}

/* Typed wrapper: owns copies of its strings, which are freed by pop until empty. */
class StrList {
    ListVoid list;
public:
    ~StrList();
    int size() const { return list.size(); }
    void add(const char *s);
    void reverse() { list.reverse(); }
    void join(char *buf, int cap) const;
};

struct JoinCtx {
    char *buf;
    int cap;
};

static void join_one(void *item, void *ctx)
{
    JoinCtx *j = (JoinCtx *)ctx;
    int used = (int)strlen(j->buf);
    int need = (int)strlen((char *)item) + 1;
    if (used > 0)
        need++;
    if (used + need < j->cap) {
        if (used > 0)
            strcat(j->buf, " ");
        strcat(j->buf, (char *)item);
    }
}

StrList::~StrList()
{
    void *p;
    while (list.size() > 0) {
        p = list.pop_front();
        free(p);
    }
}

void StrList::add(const char *s)
{
    char *copy = (char *)malloc(strlen(s) + 1);
    if (!copy)
        return;
    strcpy(copy, s);
    list.push_front(copy);
}

void StrList::join(char *buf, int cap) const
{
    JoinCtx ctx;
    ctx.buf = buf;
    ctx.cap = cap;
    buf[0] = '\0';
    list.each(join_one, &ctx);
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-20s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

int main()
{
    int i;
    long sum;
    int last = 0;
    char line[64];
    IntVec nums;
    StrList words;
    VecVoid raw;

    for (i = 0; i < 100; i++)
        nums.push(i);
    check("size after 100 push", nums.size(), 100);
    sum = 0;
    for (i = 0; i < nums.size(); i++)
        sum += nums.get(i);
    check("sum 0..99", sum, 4950L);

    for (i = 0; i < 10; i++)
        last = nums.pop_value();
    check("last popped", last, 90);
    check("size after pops", nums.size(), 90);
    sum = 0;
    for (i = 0; i < nums.size(); i++)
        sum += nums.get(i);
    check("sum 0..89", sum, 4005L);

    nums.insert_at(0, 999);
    check("front after insert", nums.get(0), 999);
    check("second after insert", nums.get(1), 0);
    check("size after insert", nums.size(), 91);

    /* strings in a list: add pushes at the front, so the first add ends up last */
    words.add("pear");
    words.add("apple");
    words.add("fig");
    words.add("kiwi");
    words.join(line, 64);
    printf("list    %s\n", line);
    if (strcmp(line, "kiwi fig apple pear") != 0)
        fails++;

    words.reverse();
    words.join(line, 64);
    printf("reversed %s\n", line);
    if (strcmp(line, "pear apple fig kiwi") != 0)
        fails++;

    check("joined length", (long)strlen(line), 19L);

    /* the raw vector holds string literals as void pointers */
    raw.push((void *)"alpha");
    raw.push((void *)"gamma");
    raw.insert(1, (void *)"beta");
    check("raw size", raw.size(), 3);
    printf("raw order %s %s %s\n", (char *)raw.at(0), (char *)raw.at(1), (char *)raw.at(2));
    if (strcmp((char *)raw.at(1), "beta") != 0)
        fails++;
    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
