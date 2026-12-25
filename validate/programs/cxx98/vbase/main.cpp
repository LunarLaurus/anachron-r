/* corpus: a device driver diamond with virtual base classes, virtual functions overridden at each level, and objects deleted through every base
   exercises: virtual base construction by the most derived class, final overrider resolution at a join, virtual destructors reached through base pointers, qualified calls to a base implementation
   needs: cxx98
   bits: 32 */

#include <stdio.h>

class Device {
public:
    Device(const char *name, int id) : name_(name), id_(id) {
        ++g_live;
        printf("construct device %s\n", name_);
    }
    virtual ~Device() {
        --g_live;
        printf("destroy device %s\n", name_);
    }
    virtual int Ping() const { return id_; }
    const char *Name() const { return name_; }
    static int g_live;
private:
    const char *name_;
    int id_;
};

int Device::g_live = 0;

class Reader : virtual public Device {
public:
    explicit Reader(const char *name) : Device(name, 0) {
        printf("construct reader part\n");
    }
    virtual ~Reader() { printf("destroy reader part\n"); }
    virtual int Ping() const { return Device::Ping() + 1; }
    virtual int Read(int n) const { return n * 2; }
};

class Writer : virtual public Device {
public:
    explicit Writer(const char *name) : Device(name, 0) {
        printf("construct writer part\n");
    }
    virtual ~Writer() { printf("destroy writer part\n"); }
    virtual int Ping() const { return Device::Ping() + 2; }
    virtual int Write(int n) const { return n + 100; }
};

/* the join must override Ping, otherwise two final overriders would compete */
class ReadWriter : public Reader, public Writer {
public:
    explicit ReadWriter(const char *name) : Device(name, 7), Reader(name), Writer(name) {
        printf("construct read-writer\n");
    }
    virtual ~ReadWriter() { printf("destroy read-writer\n"); }
    virtual int Ping() const { return Reader::Ping() + Writer::Ping(); }
};

static int g_ok = 0;

static void Expect(const char *what, int got, int want) {
    printf("%-30s %d (want %d) %s\n", what, got, want, got == want ? "ok" : "FAIL");
    if (got == want) ++g_ok;
}

int main() {
    const int kChecks = 10;

    /* the same object seen through each base */
    ReadWriter *rw = new ReadWriter("card");
    Reader *asReader = rw;
    Writer *asWriter = rw;
    Device *asDevice = rw;
    Expect("ping through Device*", asDevice->Ping(), 17);
    Expect("ping through Reader*", asReader->Ping(), 17);
    Expect("ping through Writer*", asWriter->Ping(), 17);
    Expect("read through Reader*", asReader->Read(21), 42);
    Expect("write through Writer*", asWriter->Write(5), 105);
    printf("live devices %d\n", Device::g_live);
    printf("delete through Writer*\n");
    delete asWriter;
    printf("live devices after delete %d\n", Device::g_live);

    /* a standalone reader gets its own virtual base */
    printf("standalone reader\n");
    Reader *solo = new Reader("tape");
    Expect("solo ping", solo->Ping(), 1);
    delete solo;

    /* deleting a Device* must still run every derived destructor */
    printf("delete through Device*\n");
    Device *d = new ReadWriter("disk");
    delete d;

    /* the Writer part of a standalone writer is independent of the reader one */
    Writer *wr = new Writer("printer");
    Expect("writer ping", wr->Ping(), 2);
    Expect("write 1", wr->Write(1), 101);
    delete wr;

    /* a stack object is destroyed without any virtual call */
    {
        ReadWriter local("local");
        Expect("stack ping", local.Ping(), 17);
    }

    Expect("no leaked devices", Device::g_live, 0);
    printf("%d of %d checks passed\n", g_ok, kChecks);
    return (g_ok == kChecks && Device::g_live == 0) ? 0 : 1;
}
