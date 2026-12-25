/* corpus: text adventure world with a line based script engine that tokenises commands, handles labels, variables and conditional jumps
   exercises: std::string tokenising and comparison, std::map and std::vector state, string switch chains, a fetch and dispatch loop with a step limit, const data tables of commands
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <string>
#include <vector>
#include <map>

struct Exit {
    const char *from;
    const char *dir;
    const char *to;
};

static const Exit kExits[] = {
    { "hall", "north", "cellar" },
    { "cellar", "up", "hall" },
    { "hall", "east", "garden" },
    { "garden", "west", "hall" }
};

class World {
public:
    World() : room_("hall") {
        items_["lamp"] = "hall";
        items_["key"] = "garden";
        items_["coin"] = "cellar";
    }

    bool Go(const std::string &dir) {
        unsigned i;
        for (i = 0; i < sizeof(kExits) / sizeof(kExits[0]); ++i) {
            if (room_ == kExits[i].from && dir == kExits[i].dir) {
                room_ = kExits[i].to;
                printf("  you walk %s to the %s\n", kExits[i].dir, room_.c_str());
                return true;
            }
        }
        printf("  no exit %s from the %s\n", dir.c_str(), room_.c_str());
        return false;
    }

    bool Take(const std::string &item) {
        std::map<std::string, std::string>::iterator it = items_.find(item);
        if (it == items_.end() || it->second != room_) {
            printf("  no %s here\n", item.c_str());
            return false;
        }
        it->second = "bag";
        bag_.push_back(item);
        printf("  taken: %s\n", item.c_str());
        return true;
    }

    bool Drop(const std::string &item) {
        unsigned i;
        for (i = 0; i < bag_.size(); ++i) {
            if (bag_[i] == item) {
                bag_.erase(bag_.begin() + i);
                items_[item] = room_;
                printf("  dropped: %s\n", item.c_str());
                return true;
            }
        }
        printf("  you carry no %s\n", item.c_str());
        return false;
    }

    void Look() const {
        printf("  in the %s you see:", room_.c_str());
        std::map<std::string, std::string>::const_iterator it;
        bool any = false;
        for (it = items_.begin(); it != items_.end(); ++it) {
            if (it->second == room_) {
                printf(" %s", it->first.c_str());
                any = true;
            }
        }
        printf("%s\n", any ? "" : " nothing");
    }

    void Inventory() const {
        printf("  bag holds %u item(s)", (unsigned)bag_.size());
        unsigned i;
        for (i = 0; i < bag_.size(); ++i) printf(" %s", bag_[i].c_str());
        printf("\n");
    }

    const std::string &Room() const { return room_; }
    unsigned BagSize() const { return (unsigned)bag_.size(); }
    const std::string &Where(const std::string &item) const { return items_.find(item)->second; }

private:
    std::string room_;
    std::map<std::string, std::string> items_;
    std::vector<std::string> bag_;
};

static std::vector<std::string> Split(const std::string &line) {
    std::vector<std::string> out;
    std::string cur;
    size_t i;
    for (i = 0; i <= line.size(); ++i) {
        if (i == line.size() || line[i] == ' ') {
            if (!cur.empty()) out.push_back(cur);
            cur.erase();
        } else {
            cur += line[i];
        }
    }
    return out;
}

class Engine {
public:
    explicit Engine(World &w) : world_(w), errors_(0), steps_(0) {}

    int Run(const char **lines, int count) {
        int i;
        for (i = 0; i < count; ++i) {
            std::vector<std::string> t = Split(lines[i]);
            if (t.size() == 2 && t[0] == "label") labels_[t[1]] = i;
        }
        int pc = 0;
        while (pc >= 0 && pc < count && steps_ < 500) {
            ++steps_;
            pc = Exec(Split(lines[pc]), pc);
        }
        return errors_;
    }

    int Steps() const { return steps_; }
    int Var(const std::string &name) const {
        std::map<std::string, int>::const_iterator it = vars_.find(name);
        return it == vars_.end() ? 0 : it->second;
    }

private:
    /* decimal literal or variable name, unknown names read as zero */
    int Value(const std::string &tok) const {
        if (!tok.empty() && tok[0] >= '0' && tok[0] <= '9') {
            int v = 0;
            size_t i;
            for (i = 0; i < tok.size(); ++i) v = v * 10 + (tok[i] - '0');
            return v;
        }
        return Var(tok);
    }

    /* returns the next line to run, -1 to halt */
    int Exec(const std::vector<std::string> &t, int pc) {
        if (t.empty()) return pc + 1;
        const std::string &verb = t[0];
        if (verb == "label") {
            return pc + 1;
        } else if (verb == "set" && t.size() == 3) {
            int v = Value(t[2]);
            vars_[t[1]] = v;
        } else if (verb == "add" && t.size() == 3) {
            int v = Value(t[2]);
            vars_[t[1]] += v;
        } else if (verb == "print" && t.size() == 2) {
            printf("  %s = %d\n", t[1].c_str(), Value(t[1]));
        } else if (verb == "if" && t.size() == 6 && t[4] == "jump") {
            int a = Value(t[1]);
            int b = Value(t[3]);
            bool hit = false;
            if (t[2] == "<") hit = a < b;
            else if (t[2] == ">") hit = a > b;
            else if (t[2] == "=") hit = a == b;
            if (hit) {
                std::map<std::string, int>::const_iterator it = labels_.find(t[5]);
                if (it == labels_.end()) { ++errors_; return pc + 1; }
                return it->second;
            }
        } else if (verb == "go" && t.size() == 2) {
            if (!world_.Go(t[1])) ++errors_;
        } else if (verb == "take" && t.size() == 2) {
            if (!world_.Take(t[1])) ++errors_;
        } else if (verb == "drop" && t.size() == 2) {
            if (!world_.Drop(t[1])) ++errors_;
        } else if (verb == "look") {
            world_.Look();
        } else if (verb == "inv") {
            world_.Inventory();
        } else if (verb == "say") {
            std::string words;
            unsigned i;
            for (i = 1; i < t.size(); ++i) {
                if (i > 1) words += " ";
                words += t[i];
            }
            printf("  you say: %s\n", words.c_str());
        } else if (verb == "halt") {
            return -1;
        } else {
            printf("  unknown command: %s\n", verb.c_str());
            ++errors_;
        }
        return pc + 1;
    }

    World &world_;
    int errors_;
    int steps_;
    std::map<std::string, int> vars_;
    std::map<std::string, int> labels_;
};

static const char *kScript[] = {
    "look",
    "take lamp",
    "take key",
    "go east",
    "take key",
    "go west",
    "set gold 0",
    "label loop",
    "add gold 4",
    "if gold < 20 jump loop",
    "print gold",
    "go north",
    "take coin",
    "drop lamp",
    "inv",
    "go down",
    "go up",
    "take lamp",
    "dance now",
    "say all done",
    "halt",
    "say never reached"
};

int main() {
    World world;
    Engine engine(world);
    int count = (int)(sizeof(kScript) / sizeof(kScript[0]));
    int errors = engine.Run(kScript, count);

    printf("steps %d, errors %d, gold %d\n", engine.Steps(), errors, engine.Var("gold"));
    printf("room %s, lamp in %s, bag %u\n", world.Room().c_str(),
           world.Where("lamp").c_str(), world.BagSize());

    bool ok = true;
    ok = ok && errors == 4;
    ok = ok && engine.Var("gold") == 20;
    ok = ok && world.Room() == "hall";
    ok = ok && world.Where("lamp") == "cellar";
    ok = ok && world.BagSize() == 2;
    ok = ok && engine.Steps() == 33;
    printf("%s\n", ok ? "script checks passed" : "script checks FAILED");
    return ok ? 0 : 1;
}
