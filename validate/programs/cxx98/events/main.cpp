/* corpus: event queue with polymorphic events, listeners held in a std::list, events posted from inside a handler, and a listener that retires itself
   exercises: abstract base classes with virtual calls, deleting through base pointers, downcast with static_cast after a kind check, list erase while walking, std::string building
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <list>
#include <string>

enum EventKind { EV_KEY, EV_TICK, EV_DAMAGE, EV_DEATH, EV_KIND_COUNT };

static const char *kKindNames[EV_KIND_COUNT] = { "key", "tick", "damage", "death" };

class Event {
public:
    explicit Event(EventKind k) : kind_(k) {}
    virtual ~Event() {}
    EventKind Kind() const { return kind_; }
    virtual std::string Describe() const = 0;
private:
    EventKind kind_;
};

class KeyEvent : public Event {
public:
    explicit KeyEvent(char c) : Event(EV_KEY), key_(c) {}
    char Key() const { return key_; }
    virtual std::string Describe() const { return std::string("key ") + key_; }
private:
    char key_;
};

class TickEvent : public Event {
public:
    explicit TickEvent(int t) : Event(EV_TICK), tick_(t) {}
    virtual std::string Describe() const {
        char buf[24];
        sprintf(buf, "tick %d", tick_);
        return buf;
    }
private:
    int tick_;
};

class DamageEvent : public Event {
public:
    explicit DamageEvent(int amount) : Event(EV_DAMAGE), amount_(amount) {}
    int Amount() const { return amount_; }
    virtual std::string Describe() const {
        char buf[24];
        sprintf(buf, "damage %d", amount_);
        return buf;
    }
private:
    int amount_;
};

class DeathEvent : public Event {
public:
    explicit DeathEvent(const char *who) : Event(EV_DEATH), who_(who) {}
    virtual std::string Describe() const { return who_ + " died"; }
private:
    std::string who_;
};

class Dispatcher;

class Listener {
public:
    Listener() : active_(true) {}
    virtual ~Listener() {}
    virtual void On(const Event &e, Dispatcher &d) = 0;
    bool Active() const { return active_; }
protected:
    void Retire() { active_ = false; }
private:
    bool active_;
};

/* owns the events still in the queue, listeners are owned by the caller */
class Dispatcher {
public:
    Dispatcher() {}
    ~Dispatcher() {
        while (!queue_.empty()) {
            delete queue_.front();
            queue_.pop_front();
        }
    }
    void Add(Listener *l) { listeners_.push_back(l); }
    void Post(Event *e) { queue_.push_back(e); }
    unsigned ListenerCount() const { return (unsigned)listeners_.size(); }

    /* returns how many events were handled, including ones posted while pumping */
    int Pump() {
        int handled = 0;
        while (!queue_.empty()) {
            Event *e = queue_.front();
            queue_.pop_front();
            std::list<Listener *>::iterator it = listeners_.begin();
            while (it != listeners_.end()) {
                (*it)->On(*e, *this);
                if (!(*it)->Active()) it = listeners_.erase(it);
                else ++it;
            }
            delete e;
            ++handled;
        }
        return handled;
    }
private:
    std::list<Listener *> listeners_;
    std::list<Event *> queue_;
};

class Logger : public Listener {
public:
    Logger() {
        int i;
        for (i = 0; i < EV_KIND_COUNT; ++i) counts_[i] = 0;
    }
    virtual void On(const Event &e, Dispatcher &) {
        ++counts_[e.Kind()];
        printf("  [%s] %s\n", kKindNames[e.Kind()], e.Describe().c_str());
    }
    int Count(EventKind k) const { return counts_[k]; }
private:
    int counts_[EV_KIND_COUNT];
};

/* a hero with hit points; posts a death event once when hit points run out */
class Health : public Listener {
public:
    explicit Health(int hp) : hp_(hp), dead_(false) {}
    virtual void On(const Event &e, Dispatcher &d) {
        if (e.Kind() != EV_DAMAGE || dead_) return;
        const DamageEvent &dmg = static_cast<const DamageEvent &>(e);
        hp_ -= dmg.Amount();
        printf("  hp now %d\n", hp_);
        if (hp_ <= 0) {
            dead_ = true;
            d.Post(new DeathEvent("hero"));
        }
    }
    int Hp() const { return hp_; }
private:
    int hp_;
    bool dead_;
};

class Door : public Listener {
public:
    Door() : open_(false), toggles_(0) {}
    virtual void On(const Event &e, Dispatcher &) {
        if (e.Kind() != EV_KEY) return;
        if (static_cast<const KeyEvent &>(e).Key() != 'k') return;
        open_ = !open_;
        ++toggles_;
        printf("  door is %s\n", open_ ? "open" : "closed");
    }
    bool Open() const { return open_; }
    int Toggles() const { return toggles_; }
private:
    bool open_;
    int toggles_;
};

/* retires itself after a fixed number of ticks */
class Countdown : public Listener {
public:
    explicit Countdown(int n) : left_(n) {}
    virtual void On(const Event &e, Dispatcher &) {
        if (e.Kind() != EV_TICK) return;
        if (--left_ == 0) {
            printf("  countdown finished\n");
            Retire();
        }
    }
private:
    int left_;
};

int main() {
    Logger log;
    Health hero(10);
    Door door;
    Countdown cd(2);
    int handled;
    bool ok = true;

    {
        Dispatcher d;
        d.Add(&log);
        d.Add(&hero);
        d.Add(&door);
        d.Add(&cd);
        printf("listeners: %u\n", d.ListenerCount());

        d.Post(new KeyEvent('a'));
        d.Post(new KeyEvent('k'));
        d.Post(new TickEvent(1));
        d.Post(new DamageEvent(4));
        d.Post(new DamageEvent(7));
        d.Post(new TickEvent(2));
        d.Post(new DamageEvent(1));
        d.Post(new KeyEvent('k'));
        handled = d.Pump();
        printf("handled %d events, listeners left %u\n", handled, d.ListenerCount());

        /* left in the queue on purpose, the destructor must free it */
        d.Post(new KeyEvent('z'));
    }

    printf("keys %d, ticks %d, damage %d, deaths %d\n",
           log.Count(EV_KEY), log.Count(EV_TICK), log.Count(EV_DAMAGE), log.Count(EV_DEATH));
    printf("hp %d, door toggles %d, door open %d\n", hero.Hp(), door.Toggles(), door.Open() ? 1 : 0);

    ok = ok && handled == 9;
    ok = ok && log.Count(EV_KEY) == 3 && log.Count(EV_TICK) == 2;
    ok = ok && log.Count(EV_DAMAGE) == 3 && log.Count(EV_DEATH) == 1;
    ok = ok && hero.Hp() == -1 && !door.Open();
    printf("%s\n", ok ? "event checks passed" : "event checks FAILED");
    return ok ? 0 : 1;
}
