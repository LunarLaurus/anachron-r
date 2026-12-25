/* corpus: graph algorithms with an own binary heap for Dijkstra, Kruskal with union find, Kahn topological sort on std::set, and a Bellman-Ford cross check on a generated graph
   exercises: hand written heap sift up and down, union find with path halving, comparator sorts with total order, nested loops over adjacency lists, unsigned arithmetic in a linear congruential generator
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <vector>
#include <set>
#include <algorithm>

struct Edge {
    int from;
    int to;
    int w;
};

class Graph {
public:
    explicit Graph(int n) : n_(n), adj_(n) {}
    /* undirected unless directed is true */
    void Add(int a, int b, int w, bool directed) {
        Edge e;
        e.from = a;
        e.to = b;
        e.w = w;
        adj_[a].push_back(e);
        if (!directed) {
            Edge r;
            r.from = b;
            r.to = a;
            r.w = w;
            adj_[b].push_back(r);
        }
        edges_.push_back(e);
    }
    int Size() const { return n_; }
    const std::vector<Edge> &Out(int v) const { return adj_[v]; }
    const std::vector<Edge> &All() const { return edges_; }
private:
    int n_;
    std::vector<std::vector<Edge> > adj_;
    std::vector<Edge> edges_;
};

/* a binary min heap of (distance, node), ties go to the smaller node */
class MinHeap {
public:
    struct Item {
        int dist;
        int node;
    };
    bool Empty() const { return h_.empty(); }
    void Push(Item it) {
        h_.push_back(it);
        unsigned i = h_.size() - 1;
        while (i > 0) {
            unsigned parent = (i - 1) / 2;
            if (!Less(h_[i], h_[parent])) break;
            Swap(i, parent);
            i = parent;
        }
    }
    Item Pop() {
        Item top = h_[0];
        h_[0] = h_[h_.size() - 1];
        h_.pop_back();
        unsigned i = 0;
        for (;;) {
            unsigned l = 2 * i + 1, r = l + 1, best = i;
            if (l < h_.size() && Less(h_[l], h_[best])) best = l;
            if (r < h_.size() && Less(h_[r], h_[best])) best = r;
            if (best == i) break;
            Swap(i, best);
            i = best;
        }
        return top;
    }
private:
    static bool Less(const Item &a, const Item &b) {
        if (a.dist != b.dist) return a.dist < b.dist;
        return a.node < b.node;
    }
    void Swap(unsigned a, unsigned b) {
        Item t = h_[a];
        h_[a] = h_[b];
        h_[b] = t;
    }
    std::vector<Item> h_;
};

static const int kInf = 1000000000;

static void Dijkstra(const Graph &g, int src, std::vector<int> &dist) {
    int n = g.Size();
    dist.assign(n, kInf);
    dist[src] = 0;
    MinHeap heap;
    MinHeap::Item start;
    start.dist = 0;
    start.node = src;
    heap.Push(start);
    while (!heap.Empty()) {
        MinHeap::Item cur = heap.Pop();
        if (cur.dist != dist[cur.node]) continue;   /* stale entry */
        unsigned k;
        const std::vector<Edge> &out = g.Out(cur.node);
        for (k = 0; k < out.size(); ++k) {
            int nd = cur.dist + out[k].w;
            if (nd < dist[out[k].to]) {
                dist[out[k].to] = nd;
                MinHeap::Item next;
                next.dist = nd;
                next.node = out[k].to;
                heap.Push(next);
            }
        }
    }
}

static void BellmanFord(const Graph &g, int src, std::vector<int> &dist) {
    int n = g.Size();
    int pass, i;
    unsigned k;
    dist.assign(n, kInf);
    dist[src] = 0;
    for (pass = 0; pass < n - 1; ++pass) {
        for (i = 0; i < n; ++i) {
            if (dist[i] == kInf) continue;
            const std::vector<Edge> &out = g.Out(i);
            for (k = 0; k < out.size(); ++k) {
                int nd = dist[i] + out[k].w;
                if (nd < dist[out[k].to]) dist[out[k].to] = nd;
            }
        }
    }
}

class UnionFind {
public:
    explicit UnionFind(int n) : parent_(n) {
        int i;
        for (i = 0; i < n; ++i) parent_[i] = i;
    }
    int Find(int x) {
        while (parent_[x] != x) {
            parent_[x] = parent_[parent_[x]];
            x = parent_[x];
        }
        return x;
    }
    bool Unite(int a, int b) {
        int ra = Find(a), rb = Find(b);
        if (ra == rb) return false;
        parent_[ra] = rb;
        return true;
    }
private:
    std::vector<int> parent_;
};

/* weight first, then endpoints, so the order never depends on sort stability */
struct EdgeOrder {
    bool operator()(const Edge &a, const Edge &b) const {
        if (a.w != b.w) return a.w < b.w;
        if (a.from != b.from) return a.from < b.from;
        return a.to < b.to;
    }
};

static int Kruskal(const Graph &g, int &count) {
    std::vector<Edge> sorted = g.All();
    std::sort(sorted.begin(), sorted.end(), EdgeOrder());
    UnionFind uf(g.Size());
    int total = 0;
    count = 0;
    unsigned i;
    for (i = 0; i < sorted.size(); ++i) {
        if (uf.Unite(sorted[i].from, sorted[i].to)) {
            total += sorted[i].w;
            ++count;
        }
    }
    return total;
}

/* returns false when a cycle stops the order from covering every node */
static bool TopoSort(const Graph &g, std::vector<int> &order) {
    int n = g.Size();
    std::vector<int> indeg(n, 0);
    int v;
    unsigned k;
    for (v = 0; v < n; ++v)
        for (k = 0; k < g.Out(v).size(); ++k) ++indeg[g.Out(v)[k].to];
    std::set<int> ready;
    for (v = 0; v < n; ++v) if (indeg[v] == 0) ready.insert(v);
    order.clear();
    while (!ready.empty()) {
        v = *ready.begin();
        ready.erase(ready.begin());
        order.push_back(v);
        for (k = 0; k < g.Out(v).size(); ++k) {
            int t = g.Out(v)[k].to;
            if (--indeg[t] == 0) ready.insert(t);
        }
    }
    return (int)order.size() == n;
}

class Lcg {
public:
    explicit Lcg(unsigned seed) : state_(seed) {}
    unsigned Next() {
        state_ = state_ * 1103515245u + 12345u;
        return (state_ >> 16) & 0x7fffu;
    }
private:
    unsigned state_;
};

static int g_fails = 0;

static void Expect(const char *what, int got, int want) {
    printf("%-30s %d (want %d) %s\n", what, got, want, got == want ? "ok" : "FAIL");
    if (got != want) ++g_fails;
}

int main() {    /* the textbook six node graph, distances from node 0 are known */
    Graph g(6);
    g.Add(0, 1, 7, false);
    g.Add(0, 2, 9, false);
    g.Add(0, 5, 14, false);
    g.Add(1, 2, 10, false);
    g.Add(1, 3, 15, false);
    g.Add(2, 3, 11, false);
    g.Add(2, 5, 2, false);
    g.Add(3, 4, 6, false);
    g.Add(4, 5, 9, false);
    std::vector<int> d;
    Dijkstra(g, 0, d);
    printf("dijkstra from 0:");
    int i;
    for (i = 0; i < 6; ++i) printf(" %d", d[i]);
    printf("\n");
    Expect("dist to node 3", d[3], 20);
    Expect("dist to node 4", d[4], 20);
    Expect("dist to node 5", d[5], 11);
    int mstCount = 0;
    int mst = Kruskal(g, mstCount);
    printf("minimum tree weight %d over %d edges\n", mst, mstCount);
    Expect("mst weight", mst, 33);
    Expect("mst edge count", mstCount, 5);
    /* a directed task graph: 5 before 2 and 0, 4 before 0 and 1, 2 before 3, 3 before 1 */
    Graph tasks(6);
    tasks.Add(5, 2, 1, true);
    tasks.Add(5, 0, 1, true);
    tasks.Add(4, 0, 1, true);
    tasks.Add(4, 1, 1, true);
    tasks.Add(2, 3, 1, true);
    tasks.Add(3, 1, 1, true);
    std::vector<int> order;
    bool acyclic = TopoSort(tasks, order);
    printf("task order:");
    unsigned k;
    for (k = 0; k < order.size(); ++k) printf(" %d", order[k]);
    printf("\n");
    Expect("task order is acyclic", acyclic ? 1 : 0, 1);
    Expect("first task is 4", order[0], 4);
    Expect("last task is 1", order[5], 1);
    tasks.Add(1, 4, 1, true);
    Expect("cycle detected", TopoSort(tasks, order) ? 1 : 0, 0);
    /* generated graph: Dijkstra must agree with Bellman-Ford */
    Lcg rng(2024u);
    Graph rnd(40);
    int e;
    for (e = 0; e < 60; ++e) {
        int a = (int)(rng.Next() % 40u);
        int b = (int)(rng.Next() % 40u);
        int w = 1 + (int)(rng.Next() % 20u);
        if (a != b) rnd.Add(a, b, w, false);
    }
    std::vector<int> fast, slow;
    Dijkstra(rnd, 0, fast);
    BellmanFord(rnd, 0, slow);
    int mismatch = 0, reach = 0, farthest = 0;
    for (i = 0; i < 40; ++i) {
        if (fast[i] != slow[i]) ++mismatch;
        if (fast[i] != kInf) {
            ++reach;
            if (fast[i] > farthest) farthest = fast[i];
        }
    }
    int rndCount = 0;
    int rndMst = Kruskal(rnd, rndCount);
    printf("generated: %d edges, %d reachable, farthest %d, tree %d over %d edges\n",
           (int)rnd.All().size(), reach, farthest, rndMst, rndCount);
    Expect("dijkstra agrees with bellman-ford", mismatch, 0);
    printf("%d check(s) failed\n", g_fails);
    return g_fails ? 1 : 0;
}