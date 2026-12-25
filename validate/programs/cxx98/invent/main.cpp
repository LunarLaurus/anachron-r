/* corpus: inventory with a recipe table, recursive crafting plan that fills in missing ingredients, and a stock report sorted by count
   exercises: std::map and std::vector use, dense enum tables, recursion with a depth limit, copy and commit of a trial state, integer division rounding up, functor sorts
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <map>
#include <vector>
#include <algorithm>
#include <utility>

enum Item {
    WOOD, STONE, ORE, PLANK, INGOT, AXE, PICK, ITEM_COUNT
};

static const char *kNames[ITEM_COUNT] = {
    "wood", "stone", "ore", "plank", "ingot", "axe", "pick"
};

struct Recipe {
    int out;
    int outCount;
    int inCount;
    int in[2];
    int need[2];
};

/* the first recipe that yields an item is the one used when planning */
static const Recipe kRecipes[] = {
    { PLANK, 4, 1, { WOOD, 0 }, { 2, 0 } },
    { INGOT, 1, 2, { ORE, STONE }, { 2, 1 } },
    { AXE, 1, 2, { PLANK, INGOT }, { 3, 2 } },
    { PICK, 1, 2, { PLANK, INGOT }, { 2, 3 } }
};

static const Recipe *FindRecipe(int item) {
    unsigned i;
    for (i = 0; i < sizeof(kRecipes) / sizeof(kRecipes[0]); ++i)
        if (kRecipes[i].out == item) return &kRecipes[i];
    return 0;
}

class Inventory {
public:
    Inventory() {}

    int Count(int item) const {
        std::map<int, int>::const_iterator it = counts_.find(item);
        return it == counts_.end() ? 0 : it->second;
    }

    void Add(int item, int n) { counts_[item] += n; }

    bool Take(int item, int n) {
        if (Count(item) < n) return false;
        counts_[item] -= n;
        if (counts_[item] == 0) counts_.erase(item);
        return true;
    }

    /* makes sure at least n of item exist, crafting ingredients as needed */
    bool Ensure(int item, int n, int depth) {
        if (Count(item) >= n) return true;
        if (depth > 6) return false;
        const Recipe *r = FindRecipe(item);
        if (r == 0) return false;
        int missing = n - Count(item);
        int batches = (missing + r->outCount - 1) / r->outCount;
        int b, j;
        for (b = 0; b < batches; ++b) {
            for (j = 0; j < r->inCount; ++j) {
                if (!Ensure(r->in[j], r->need[j], depth + 1)) return false;
                Take(r->in[j], r->need[j]);
            }
            Add(item, r->outCount);
            log_.push_back(item);
        }
        return true;
    }

    /* plans on a copy so a failed request leaves the stock untouched */
    bool Craft(int item, int n) {
        Inventory trial(*this);
        if (!trial.Ensure(item, n, 0)) return false;
        *this = trial;
        return true;
    }

    const std::vector<int> &Log() const { return log_; }

    void Print() const {
        std::vector<std::pair<int, int> > rows;
        std::map<int, int>::const_iterator it;
        for (it = counts_.begin(); it != counts_.end(); ++it)
            rows.push_back(std::make_pair(it->second, it->first));
        std::sort(rows.begin(), rows.end(), ByCountThenItem());
        unsigned i;
        for (i = 0; i < rows.size(); ++i)
            printf("  %-6s %3d\n", kNames[rows[i].second], rows[i].first);
    }

private:
    struct ByCountThenItem {
        bool operator()(const std::pair<int, int> &a, const std::pair<int, int> &b) const {
            if (a.first != b.first) return a.first > b.first;
            return a.second < b.second;
        }
    };
    std::map<int, int> counts_;
    std::vector<int> log_;
};

static int g_fails = 0;

static void Expect(const char *what, int got, int want) {
    printf("%-28s got %d want %d %s\n", what, got, want, got == want ? "ok" : "FAIL");
    if (got != want) ++g_fails;
}

int main() {
    Inventory inv;
    inv.Add(WOOD, 5);
    inv.Add(STONE, 3);
    inv.Add(ORE, 6);

    unsigned before;
    bool ok;

    printf("request 1 axe\n");
    ok = inv.Craft(AXE, 1);
    printf("  crafted %s, steps %u\n", ok ? "yes" : "no", (unsigned)inv.Log().size());
    unsigned k;
    for (k = 0; k < inv.Log().size(); ++k) printf("    step %s\n", kNames[inv.Log()[k]]);
    inv.Print();
    Expect("axe count", inv.Count(AXE), 1);
    Expect("planks left", inv.Count(PLANK), 1);
    Expect("wood left", inv.Count(WOOD), 3);

    printf("request 2 pick\n");
    before = inv.Log().size();
    ok = inv.Craft(PICK, 1);
    printf("  pick %s\n", ok ? "made" : "refused, stock kept");
    Expect("refused pick adds no steps", inv.Log().size() == before ? 1 : 0, 1);

    printf("stock on hand:\n");
    inv.Add(STONE, 4);
    inv.Add(ORE, 4);
    inv.Print();

    printf("request 3 pick\n");
    ok = inv.Craft(PICK, 1);
    printf("  pick %s, ore left %d, stone left %d\n", ok ? "made" : "refused",
           inv.Count(ORE), inv.Count(STONE));
    Expect("pick count", inv.Count(PICK), 1);
    Expect("ingot left", inv.Count(INGOT), 0);
    Expect("ore left", inv.Count(ORE), 0);

    printf("request 4 five stone, no recipe makes stone\n");
    ok = inv.Craft(STONE, 5);
    printf("  stone request %s, stone still %d\n", ok ? "ok" : "refused", inv.Count(STONE));
    Expect("unmakeable request refused", ok ? 1 : 0, 0);
    Expect("stone unchanged", inv.Count(STONE), 2);

    printf("final stock:\n");
    inv.Print();
    printf("%d check(s) failed\n", g_fails);
    return g_fails ? 1 : 0;
}
