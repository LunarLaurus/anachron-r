/* corpus: scene graph with 4x4 float matrices, local and world transforms, axis aligned bounding boxes and a culling and overlap pass
   exercises: float arithmetic in loops over 4x4 arrays, matrix products, recursive tree walks with owned children, min and max reductions over transformed corners, tolerance compares
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <math.h>
#include <vector>

struct Vec3 {
    float x;
    float y;
    float z;
};

/* row major, the translation sits in the last column */
struct Mat4 {
    float m[16];
};

static Mat4 Identity() {
    Mat4 r;
    int i;
    for (i = 0; i < 16; ++i) r.m[i] = (i % 5 == 0) ? 1.0f : 0.0f;
    return r;
}

static Mat4 Mul(const Mat4 &a, const Mat4 &b) {
    Mat4 r;
    int row, col, k;
    float s;
    for (row = 0; row < 4; ++row) {
        for (col = 0; col < 4; ++col) {
            s = 0.0f;
            for (k = 0; k < 4; ++k) s += a.m[row * 4 + k] * b.m[k * 4 + col];
            r.m[row * 4 + col] = s;
        }
    }
    return r;
}

static Mat4 Translate(float x, float y, float z) {
    Mat4 r = Identity();
    r.m[3] = x;
    r.m[7] = y;
    r.m[11] = z;
    return r;
}

/* a quarter turn about Z, written with exact cosine 0 and sine 1 */
static Mat4 RotateZ90() {
    Mat4 r = Identity();
    r.m[0] = 0.0f;
    r.m[1] = -1.0f;
    r.m[4] = 1.0f;
    r.m[5] = 0.0f;
    return r;
}

static Vec3 MakePoint(float x, float y, float z) {
    Vec3 r;
    r.x = x;
    r.y = y;
    r.z = z;
    return r;
}

static Vec3 Apply(const Mat4 &m, Vec3 p) {
    Vec3 r;
    r.x = m.m[0] * p.x + m.m[1] * p.y + m.m[2] * p.z + m.m[3];
    r.y = m.m[4] * p.x + m.m[5] * p.y + m.m[6] * p.z + m.m[7];
    r.z = m.m[8] * p.x + m.m[9] * p.y + m.m[10] * p.z + m.m[11];
    return r;
}

static Vec3 MinV(Vec3 a, Vec3 b) {
    Vec3 r;
    r.x = a.x < b.x ? a.x : b.x;
    r.y = a.y < b.y ? a.y : b.y;
    r.z = a.z < b.z ? a.z : b.z;
    return r;
}

static Vec3 MaxV(Vec3 a, Vec3 b) {
    Vec3 r;
    r.x = a.x > b.x ? a.x : b.x;
    r.y = a.y > b.y ? a.y : b.y;
    r.z = a.z > b.z ? a.z : b.z;
    return r;
}

static bool Overlap(Vec3 alo, Vec3 ahi, Vec3 blo, Vec3 bhi) {
    return alo.x <= bhi.x && blo.x <= ahi.x &&
           alo.y <= bhi.y && blo.y <= ahi.y &&
           alo.z <= bhi.z && blo.z <= ahi.z;
}

enum NodeKind { NODE_GROUP, NODE_MESH, NODE_LIGHT };

class Node {
public:
    Node(const char *name, NodeKind kind, const Mat4 &local)
        : name_(name), kind_(kind), local_(local), world_(Identity()), hasBox_(false) {
        lo_.x = lo_.y = lo_.z = 0.0f;
        hi_ = lo_;
    }
    ~Node() {
        unsigned i;
        for (i = 0; i < children_.size(); ++i) delete children_[i];
    }
    void SetBox(Vec3 lo, Vec3 hi) {
        lo_ = lo;
        hi_ = hi;
        hasBox_ = true;
    }
    Node *Add(Node *child) {
        children_.push_back(child);
        return child;
    }
    void Update(const Mat4 &parentWorld) {
        world_ = Mul(parentWorld, local_);
        unsigned i;
        for (i = 0; i < children_.size(); ++i) children_[i]->Update(world_);
    }
    /* the box of a rotated node is the min and max of its eight transformed corners */
    void WorldBox(Vec3 &lo, Vec3 &hi) const {
        Vec3 corners[8];
        int c;
        for (c = 0; c < 8; ++c) {
            Vec3 p;
            p.x = (c & 1) ? hi_.x : lo_.x;
            p.y = (c & 2) ? hi_.y : lo_.y;
            p.z = (c & 4) ? hi_.z : lo_.z;
            corners[c] = Apply(world_, p);
        }
        lo = corners[0];
        hi = corners[0];
        for (c = 1; c < 8; ++c) {
            lo = MinV(lo, corners[c]);
            hi = MaxV(hi, corners[c]);
        }
    }
    void Flatten(std::vector<const Node *> &out, int depth, int &maxDepth) const {
        out.push_back(this);
        if (depth > maxDepth) maxDepth = depth;
        unsigned i;
        for (i = 0; i < children_.size(); ++i) children_[i]->Flatten(out, depth + 1, maxDepth);
    }
    const char *Name() const { return name_; }
    NodeKind Kind() const { return kind_; }
    bool HasBox() const { return hasBox_; }
    const Mat4 &World() const { return world_; }
private:
    const char *name_;
    NodeKind kind_;
    Mat4 local_;
    Mat4 world_;
    Vec3 lo_;
    Vec3 hi_;
    bool hasBox_;
    std::vector<Node *> children_;
};

static void PrintTree(const Node *n, int depth) {
    Vec3 lo, hi;
    int i;
    for (i = 0; i < depth; ++i) printf("  ");
    if (n->HasBox()) {
        n->WorldBox(lo, hi);
        printf("%s: lo (%.2f, %.2f, %.2f) hi (%.2f, %.2f, %.2f)\n", n->Name(),
               lo.x, lo.y, lo.z, hi.x, hi.y, hi.z);
    } else {
        printf("%s (group)\n", n->Name());
    }
}

static int g_fails = 0;

static void Near(const char *what, float got, float want) {
    float err = got - want;
    if (err < 0.0f) err = -err;
    printf("%-26s %.2f want %.2f %s\n", what, got, want, err < 0.0001f ? "ok" : "FAIL");
    if (err >= 0.0001f) ++g_fails;
}

int main() {
    /* the root holds everything, children are placed relative to their parent */
    Node root("root", NODE_GROUP, Identity());
    Node *ship = root.Add(new Node("ship", NODE_MESH, Translate(4.0f, 0.0f, 0.0f)));
    ship->SetBox(MakePoint(-1.0f, -1.0f, -1.0f), MakePoint(1.0f, 1.0f, 1.0f));
    Node *engine = ship->Add(new Node("engine", NODE_MESH, Translate(0.0f, 1.0f, 0.0f)));
    engine->SetBox(MakePoint(-0.5f, -0.5f, -0.5f), MakePoint(0.5f, 0.5f, 0.5f));

    /* rotated crate: local box is turned a quarter about Z, then moved left */
    Node *crate = root.Add(new Node("crate", NODE_MESH,
                                    Mul(Translate(-2.0f, 0.0f, 0.0f), RotateZ90())));
    crate->SetBox(MakePoint(0.0f, 0.0f, 0.0f), MakePoint(2.0f, 1.0f, 1.0f));

    Node *lamp = root.Add(new Node("lamp", NODE_LIGHT, Translate(0.0f, 5.0f, 0.0f)));
    lamp->SetBox(MakePoint(0.0f, 0.0f, 0.0f), MakePoint(0.0f, 0.0f, 0.0f));

    root.Update(Identity());

    std::vector<const Node *> all;
    int maxDepth = 0;
    root.Flatten(all, 0, maxDepth);
    unsigned i;
    for (i = 0; i < all.size(); ++i) PrintTree(all[i], 0);
    printf("tree depth %d, nodes %u\n", maxDepth, (unsigned)all.size());

    Near("engine world x", Apply(engine->World(), MakePoint(0.0f, 0.0f, 0.0f)).x, 4.0f);
    Near("engine world y", Apply(engine->World(), MakePoint(0.0f, 0.0f, 0.0f)).y, 1.0f);

    /* crate box after rotation and move, by hand: x in -3..-2, y in 0..2 */
    Vec3 clo, chi;
    crate->WorldBox(clo, chi);
    Near("crate lo x", clo.x, -3.0f);
    Near("crate hi y", chi.y, 2.0f);
    Near("crate hi x", chi.x, -2.0f);

    /* pairs of boxed nodes whose boxes overlap */
    int pairs = 0;
    unsigned a, b;
    for (a = 0; a < all.size(); ++a) {
        for (b = a + 1; b < all.size(); ++b) {
            if (!all[a]->HasBox() || !all[b]->HasBox()) continue;
            Vec3 alo, ahi, blo, bhi;
            all[a]->WorldBox(alo, ahi);
            all[b]->WorldBox(blo, bhi);
            if (Overlap(alo, ahi, blo, bhi)) {
                ++pairs;
                printf("overlap: %s and %s\n", all[a]->Name(), all[b]->Name());
            }
        }
    }

    /* culling against a view box, groups are always kept */
    Vec3 view_lo = MakePoint(-4.0f, -4.0f, -4.0f);
    Vec3 view_hi = MakePoint(4.0f, 4.0f, 4.0f);
    int visible = 0;
    for (i = 0; i < all.size(); ++i) {
        if (!all[i]->HasBox()) continue;
        Vec3 lo, hi;
        all[i]->WorldBox(lo, hi);
        if (Overlap(lo, hi, view_lo, view_hi)) ++visible;
    }
    printf("pairs %d, visible %d\n", pairs, visible);
    if (pairs != 1) ++g_fails;
    if (visible != 3) ++g_fails;

    printf("%d check(s) failed\n", g_fails);
    return g_fails ? 1 : 0;
}
