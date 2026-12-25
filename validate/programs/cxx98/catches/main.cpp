/* corpus: a small exception hierarchy for a config loader, with handlers ordered most-derived first and rethrow through a middle layer
   exercises: virtual dispatch on caught objects, catch by const reference, rethrow with throw, a switch that throws several dynamic types, handler selection by type
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <string>
#include <stdexcept>

class AppError {
public:
    AppError(int code) : code_(code) {}
    virtual ~AppError() {}
    virtual std::string Describe() const {
        char buf[32];
        sprintf(buf, "app code %d", code_);
        return buf;
    }
    int Code() const { return code_; }
private:
    int code_;
};

class IoError : public AppError {
public:
    IoError(int code) : AppError(code) {}
    virtual std::string Describe() const {
        char buf[48];
        sprintf(buf, "io failure, code %d", Code());
        return buf;
    }
};

class ConfigError : public AppError {
public:
    ConfigError(int code) : AppError(code) {}
    virtual std::string Describe() const {
        return "config rejected";
    }
};

/* a missing key is a config error with a name, so it derives from ConfigError */
class MissingKey : public ConfigError {
public:
    MissingKey(const char *key) : ConfigError(3), key_(key) {}
    virtual std::string Describe() const {
        return std::string("missing key ") + key_;
    }
private:
    std::string key_;
};

struct Scenario {
    int kind;
    int code;
    const char *tag;
};

/* table of inputs, kind selects which exception type the loader throws */
static const Scenario kScenarios[] = {
    { 0, 0, "clean" },
    { 1, 404, "disk" },
    { 2, 12, "syntax" },
    { 3, 0, "timeout" },
    { 4, 99, "raw" },
    { 5, 7, "range" },
    { 2, 40, "section" }
};

static int g_rethrown = 0;

static void Load(const Scenario &s) {
    switch (s.kind) {
    case 0:
        return;
    case 1:
        throw IoError(s.code);
    case 2:
        throw ConfigError(s.code);
    case 3:
        throw MissingKey(s.tag);
    case 4:
        throw s.code;
    default:
        throw std::out_of_range(s.tag);
    }
}

/* adds no handling of its own, it only counts and passes the object on unchanged */
static void Middle(const Scenario &s) {
    try {
        Load(s);
    } catch (const AppError &e) {
        ++g_rethrown;
        printf("  middle sees %s, rethrowing\n", e.Describe().c_str());
        throw;
    }
}

static int g_handled[4];

static void Classify(const Scenario &s) {
    printf("%s:\n", s.tag);
    try {
        Middle(s);
        printf("  no error\n");
        ++g_handled[0];
    } catch (const MissingKey &e) {
        printf("  key error: %s\n", e.Describe().c_str());
        ++g_handled[1];
    } catch (const AppError &e) {
        printf("  app error: %s\n", e.Describe().c_str());
        ++g_handled[2];
    } catch (const int &raw) {
        printf("  raw value %d\n", raw);
        ++g_handled[3];
    } catch (const std::exception &e) {
        printf("  std error: %s\n", e.what());
    }
}

int main() {
    unsigned n = sizeof(kScenarios) / sizeof(kScenarios[0]);
    unsigned i;
    for (i = 0; i < n; ++i) Classify(kScenarios[i]);

    printf("summary: clean %d, missing key %d, app %d, raw %d, rethrown %d\n",
           g_handled[0], g_handled[1], g_handled[2], g_handled[3], g_rethrown);

    /* a subclass caught through its base must still report its own text */
    bool ok = true;
    try {
        throw IoError(5);
    } catch (AppError &e) {
        std::string text = e.Describe();
        printf("through base: %s\n", text.c_str());
        ok = ok && text == "io failure, code 5";
    }

    /* the more derived clause must come first, otherwise it is never reached */
    try {
        throw MissingKey("port");
    } catch (const MissingKey &e) {
        printf("missing clause took: %s\n", e.Describe().c_str());
        ok = ok && e.Code() == 3;
    } catch (const ConfigError &e) {
        printf("config clause took: %s\n", e.Describe().c_str());
        ok = false;
    }

    ok = ok && g_handled[0] == 1 && g_handled[1] == 1 && g_handled[2] == 3;
    ok = ok && g_handled[3] == 1 && g_rethrown == 4;
    printf("%s\n", ok ? "all handlers checked" : "handler check FAILED");
    return ok ? 0 : 1;
}
