/* corpus: binary message serialiser in its own namespace, with overloaded stream style operators, list templates and a checksum over the encoded bytes
   exercises: operator overloads as members and as free functions in a namespace, chained operator calls, function templates over std::vector, unsigned shifts and masks, sign recovery without casts that overflow, bounds checks on short input
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <stddef.h>
#include <string>
#include <vector>

namespace wire {

typedef std::vector<unsigned char> Bytes;

class Writer {
public:
    explicit Writer(Bytes &out) : out_(out) {}
    Writer &operator<<(unsigned char v) {
        out_.push_back(v);
        return *this;
    }
    Writer &operator<<(unsigned short v) {
        out_.push_back((unsigned char)(v >> 8));
        out_.push_back((unsigned char)(v & 0xffu));
        return *this;
    }
    Writer &operator<<(unsigned int v) {
        *this << (unsigned short)(v >> 16);
        *this << (unsigned short)(v & 0xffffu);
        return *this;
    }
    /* two's complement, so -2 becomes 0xfffffffe */
    Writer &operator<<(int v) {
        return *this << (unsigned int)v;
    }
    Writer &operator<<(const std::string &s) {
        *this << (unsigned short)s.size();
        unsigned i;
        for (i = 0; i < s.size(); ++i) out_.push_back((unsigned char)s[i]);
        return *this;
    }
private:
    Bytes &out_;
};

class Reader {
public:
    explicit Reader(const Bytes &in) : in_(in), pos_(0), ok_(true) {}
    bool Ok() const { return ok_; }
    void Fail() { ok_ = false; }
    Reader &operator>>(unsigned char &v) {
        if (Need(1)) v = in_[pos_++];
        return *this;
    }
    Reader &operator>>(unsigned short &v) {
        unsigned char hi = 0, lo = 0;
        *this >> hi >> lo;
        v = (unsigned short)((hi << 8) | lo);
        return *this;
    }
    Reader &operator>>(unsigned int &v) {
        unsigned short hi = 0, lo = 0;
        *this >> hi >> lo;
        v = ((unsigned int)hi << 16) | lo;
        return *this;
    }
    Reader &operator>>(int &v) {
        unsigned int u = 0;
        *this >> u;
        v = FromTwos(u);
        return *this;
    }
    Reader &operator>>(std::string &s) {
        unsigned short n = 0;
        *this >> n;
        s.erase();
        if (!ok_ || !Need(n)) return *this;
        unsigned i;
        for (i = 0; i < n; ++i) s += (char)in_[pos_++];
        return *this;
    }
private:
    /* the top bit marks negative values, computed without signed overflow */
    static int FromTwos(unsigned int u) {
        if (u < 0x80000000u) return (int)u;
        return -(int)(0xffffffffu - u) - 1;
    }
    bool Need(unsigned n) {
        if (!ok_ || pos_ + n > in_.size()) {
            ok_ = false;
            return false;
        }
        return true;
    }
    const Bytes &in_;
    size_t pos_;
    bool ok_;
};

template <class T>
Writer &PutList(Writer &w, const std::vector<T> &v) {
    w << (unsigned short)v.size();
    unsigned i;
    for (i = 0; i < v.size(); ++i) w << v[i];
    return w;
}

template <class T>
Reader &GetList(Reader &r, std::vector<T> &v) {
    unsigned short n = 0;
    unsigned i;
    v.clear();
    r >> n;
    for (i = 0; i < n && r.Ok(); ++i) {
        T item = T();
        r >> item;
        if (r.Ok()) v.push_back(item);
    }
    return r;
}

struct Point {
    int x;
    int y;
};

Writer &operator<<(Writer &w, const Point &p) { return w << p.x << p.y; }
Reader &operator>>(Reader &r, Point &p) { return r >> p.x >> p.y; }

struct Message {
    unsigned int id;
    std::string name;
    std::vector<int> values;
    Point origin;
    unsigned char flags;
};

static const unsigned short kMagic = 0x574du;

Writer &operator<<(Writer &w, const Message &m) {
    w << kMagic << m.id << m.name;
    PutList(w, m.values);
    return w << m.origin << m.flags;
}

Reader &operator>>(Reader &r, Message &m) {
    unsigned short magic = 0;
    r >> magic;
    if (magic != kMagic) r.Fail();
    r >> m.id >> m.name;
    GetList(r, m.values);
    return r >> m.origin >> m.flags;
}

}  /* namespace wire */

using namespace wire;

/* Adler style sum over the encoded bytes */
static unsigned Checksum(const Bytes &b) {
    unsigned a = 1, s = 0;
    unsigned i;
    for (i = 0; i < b.size(); ++i) {
        a = (a + b[i]) % 65521u;
        s = (s + a) % 65521u;
    }
    return (s << 16) | a;
}

static int g_fails = 0;

static void Expect(const char *what, bool ok) {
    printf("%-30s %s\n", what, ok ? "ok" : "FAIL");
    if (!ok) ++g_fails;
}

int main() {
    Message m;
    m.id = 7;
    m.name = "node";
    m.values.push_back(1);
    m.values.push_back(-2);
    m.values.push_back(300);
    m.origin.x = -5;
    m.origin.y = 12;
    m.flags = 0x81;

    Bytes buf;
    Writer w(buf);
    w << m;
    printf("encoded %u bytes, checksum %08x\n", (unsigned)buf.size(), Checksum(buf));
    Expect("encoded size is 35", buf.size() == 35);
    Expect("magic bytes first", buf[0] == 0x57 && buf[1] == 0x4d);

    Message back;
    Reader r(buf);
    r >> back;
    Expect("decodes without error", r.Ok());
    Expect("id and name survive", back.id == 7 && back.name == "node");
    Expect("list survives", back.values.size() == 3 && back.values[1] == -2);
    Expect("point survives", back.origin.x == -5 && back.origin.y == 12);
    Expect("flags survive", back.flags == 0x81);

    Bytes word;
    Writer ww(word);
    ww << 0x01020304u;
    Expect("big endian word", word.size() == 4 && word[0] == 1 && word[3] == 4);

    Bytes neg;
    Writer nw(neg);
    nw << -2;
    Reader nr(neg);
    int back2 = 0;
    nr >> back2;
    Expect("negative int round trip", nr.Ok() && back2 == -2);

    Bytes shortBuf;
    unsigned i;
    for (i = 0; i < 20; ++i) shortBuf.push_back(buf[i]);
    Message cut;
    Reader cr(shortBuf);
    cr >> cut;
    printf("truncated input ok flag: %d\n", cr.Ok() ? 1 : 0);
    Expect("truncated input is flagged", !cr.Ok());

    printf("%d check(s) failed\n", g_fails);
    return g_fails ? 1 : 0;
}
