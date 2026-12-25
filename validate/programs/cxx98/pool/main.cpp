/* corpus: fixed object pool and bump arena behind class-level operator new, plus a shared smart pointer that returns objects to the pool
   exercises: operator new and delete overloads in a class hierarchy, placement arguments, unions for alignment, free lists kept in index arrays, function-local statics, copy and swap of reference-counted handles
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <stddef.h>
#include <stdexcept>

/* free cells are linked by index so the cell storage holds only objects */
template <class T, unsigned N>
class Pool {
public:
    Pool() : head_(0), used_(0) {
        unsigned i;
        for (i = 0; i < N; ++i) next_[i] = i + 1;
    }
    void *Alloc(size_t sz) {
        if (sz > sizeof(T)) throw std::runtime_error("pool: request too large");
        if (head_ == N) throw std::runtime_error("pool: exhausted");
        unsigned idx = head_;
        head_ = next_[idx];
        ++used_;
        return static_cast<void *>(cells_[idx].raw);
    }
    void Free(void *p) {
        unsigned idx;
        for (idx = 0; idx < N; ++idx) {
            if (static_cast<void *>(cells_[idx].raw) == p) {
                next_[idx] = head_;
                head_ = idx;
                --used_;
                return;
            }
        }
        throw std::runtime_error("pool: pointer not from this pool");
    }
    unsigned InUse() const { return used_; }
private:
    union Cell {
        double d;
        long l;
        void *p;
        unsigned char raw[sizeof(T)];
    };
    Cell cells_[N];
    unsigned next_[N];
    unsigned head_;
    unsigned used_;
};

/* bump allocator for placement new, objects are never freed one by one */
class Arena {
public:
    Arena() : used_(0), count_(0) {}
    void *Take(size_t sz) {
        unsigned units = (unsigned)((sz + sizeof(Unit) - 1) / sizeof(Unit));
        if (used_ + units > kUnits) throw std::runtime_error("arena full");
        void *p = static_cast<void *>(&units_[used_]);
        used_ += units;
        ++count_;
        return p;
    }
    unsigned Count() const { return count_; }
private:
    union Unit {
        double d;
        long l;
        void *p;
    };
    enum { kUnits = 16 };
    Unit units_[kUnits];
    unsigned used_;
    unsigned count_;
};

class Widget {
public:
    explicit Widget(int id) : id_(id) { ++g_live; }
    virtual ~Widget() { --g_live; }
    virtual int Score() const { return id_; }
    static void *operator new(size_t sz);
    static void operator delete(void *p);
    static int g_live;
protected:
    int id_;
};

int Widget::g_live = 0;

/* the pool is a function local static, so it is built on first use */
static Pool<Widget, 4> &WidgetPool() {
    static Pool<Widget, 4> pool;
    return pool;
}

void *Widget::operator new(size_t sz) { return WidgetPool().Alloc(sz); }
void Widget::operator delete(void *p) { WidgetPool().Free(p); }

/* adds no data members, so it still fits the pool cells, but scores differently */
class Gadget : public Widget {
public:
    explicit Gadget(int id) : Widget(id) {}
    virtual int Score() const { return id_ * 2; }
};

class Spark {
public:
    explicit Spark(int v) : v_(v) {}
    static void *operator new(size_t sz, Arena &a) { return a.Take(sz); }
    static void operator delete(void *, Arena &) {}
    int V() const { return v_; }
private:
    int v_;
};

/* a counted handle, the last copy to go deletes the object */
template <class T>
class Ptr {
public:
    explicit Ptr(T *p = 0) : p_(p), refs_(p ? new int(1) : 0) {}
    Ptr(const Ptr &o) : p_(o.p_), refs_(o.refs_) {
        if (refs_) ++*refs_;
    }
    Ptr &operator=(const Ptr &o) {
        Ptr tmp(o);
        Swap(tmp);
        return *this;
    }
    ~Ptr() { Release(); }
    T *operator->() const { return p_; }
    T &operator*() const { return *p_; }
    int Users() const { return refs_ ? *refs_ : 0; }
private:
    void Swap(Ptr &o) {
        T *tp = p_;
        p_ = o.p_;
        o.p_ = tp;
        int *tr = refs_;
        refs_ = o.refs_;
        o.refs_ = tr;
    }
    void Release() {
        if (refs_ && --*refs_ == 0) {
            delete p_;
            delete refs_;
        }
        p_ = 0;
        refs_ = 0;
    }
    T *p_;
    int *refs_;
};

static int g_fails = 0;

static void Expect(const char *what, int got, int want) {
    printf("%-30s %d (want %d) %s\n", what, got, want, got == want ? "ok" : "FAIL");
    if (got != want) ++g_fails;
}

int main() {
    int i;
    Widget *w[4];
    for (i = 0; i < 4; ++i) w[i] = new Widget(i + 1);
    Expect("pool full after four", (int)WidgetPool().InUse(), 4);

    bool refused = false;
    try {
        Widget *extra = new Widget(99);
        delete extra;
    } catch (const std::runtime_error &e) {
        refused = true;
        printf("fifth allocation: %s\n", e.what());
    }
    Expect("fifth allocation refused", refused ? 1 : 0, 1);

    delete w[1];
    delete w[2];
    Expect("in use after two frees", (int)WidgetPool().InUse(), 2);
    w[1] = new Widget(10);
    w[2] = new Widget(11);
    Expect("cells are reused", (int)WidgetPool().InUse(), 4);
    Expect("live widgets", Widget::g_live, 4);
    Expect("reused scores", w[1]->Score() + w[2]->Score(), 21);

    for (i = 0; i < 4; ++i) delete w[i];
    Expect("empty after deleting all", (int)WidgetPool().InUse(), 0);

    /* a gadget deleted through a base pointer returns its cell */
    Widget *g = new Gadget(30);
    Expect("gadget score is virtual", g->Score(), 60);
    delete g;
    Expect("gadget cell returned", (int)WidgetPool().InUse(), 0);

    /* shared handles: the object dies with the last copy */
    Ptr<Widget> a(new Widget(20));
    Expect("one user", a.Users(), 1);
    {
        Ptr<Widget> b = a;
        Expect("two users", a.Users(), 2);
        Expect("shared score", b->Score(), 20);
    }
    Expect("back to one user", a.Users(), 1);
    a = Ptr<Widget>(new Widget(21));
    Expect("old object freed on assign", (int)WidgetPool().InUse(), 1);
    Expect("new object score", a->Score(), 21);

    /* placement arguments: sparks come from the arena, not the pool */
    Arena arena;
    Spark *sparks[3];
    int sum = 0;
    for (i = 0; i < 3; ++i) sparks[i] = new (arena) Spark(i * 5 + 1);
    for (i = 0; i < 3; ++i) sum += sparks[i]->V();
    printf("arena holds %u sparks, sum %d\n", arena.Count(), sum);
    Expect("spark sum", sum, 18);
    Expect("arena count", (int)arena.Count(), 3);
    for (i = 0; i < 3; ++i) sparks[i]->~Spark();

    Expect("live widgets at end", Widget::g_live, 1);
    printf("%d check(s) failed\n", g_fails);
    return g_fails ? 1 : 0;
}
