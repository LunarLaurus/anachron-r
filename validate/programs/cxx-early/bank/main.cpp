/* corpus: bank accounts and a replayed transaction script, driven by virtual functions
   exercises: virtual dispatch through base pointers, a non-virtual wrapper over a pure virtual, a dense switch over an enum, bit fields, a file-scope table of structs, long money arithmetic in cents
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

enum OpKind { OP_DEPOSIT, OP_WITHDRAW, OP_MONTH_END, OP_FREEZE, OP_KINDS };

struct Op {
    int kind;
    int account;
    long cents;
};

/* the script is data, so the same run can be replayed at either word size */
static const Op script[] = {
    { OP_DEPOSIT, 0, 100000L },
    { OP_DEPOSIT, 1, 50000L },
    { OP_WITHDRAW, 1, 60000L },
    { OP_WITHDRAW, 0, 20000L },
    { OP_WITHDRAW, 0, 1000L },
    { OP_WITHDRAW, 0, 1000L },
    { OP_WITHDRAW, 0, 1000L },
    { OP_MONTH_END, -1, 0L },
    { OP_FREEZE, 1, 0L },
    { OP_WITHDRAW, 1, 100L },
    { OP_DEPOSIT, 1, 5000L },
    { OP_WITHDRAW, 0, 5000L },
    { OP_MONTH_END, -1, 0L }
};

class Account {
protected:
    long balance;
    int number;
    struct Flags {
        unsigned frozen : 1;
        unsigned closed : 1;
    } flags;
    /* the wrapper checks the frozen flag once, so subclasses cannot forget it */
    virtual int take(long cents) = 0;
public:
    Account(int n, long open) : balance(open), number(n)
    {
        flags.frozen = 0;
        flags.closed = 0;
    }
    virtual ~Account() {}
    virtual const char *kind() const = 0;
    /* returns the net change to the balance for the month, sign included */
    virtual long month_end() = 0;
    int withdraw(long cents)
    {
        if (flags.frozen)
            return -1;
        return take(cents);
    }
    void deposit(long cents) { balance += cents; }
    void freeze() { flags.frozen = 1; }
    long get_balance() const { return balance; }
    int get_number() const { return number; }
};

/* Savings: at most three withdrawals a month and no overdraft; earns interest. */
class Savings : public Account {
    int withdrawals;
    int limit;
public:
    Savings(int n, long open) : Account(n, open), withdrawals(0), limit(3) {}
    const char *kind() const { return "savings"; }
    long month_end()
    {
        long interest = balance * 50L / 10000L;
        balance += interest;
        withdrawals = 0;
        return interest;
    }
protected:
    int take(long cents)
    {
        if (withdrawals >= limit || balance - cents < 0)
            return -1;
        withdrawals++;
        balance -= cents;
        return 0;
    }
};

/* Checking: may dip into an overdraft, and pays a flat fee while overdrawn. */
class Checking : public Account {
    long overdraft;
    long fee;
public:
    Checking(int n, long open) : Account(n, open), overdraft(15000L), fee(2500L) {}
    const char *kind() const { return "checking"; }
    long month_end()
    {
        if (balance >= 0)
            return 0L;
        balance -= fee;
        return -fee;
    }
protected:
    int take(long cents)
    {
        if (balance - cents < -overdraft)
            return -1;
        balance -= cents;
        return 0;
    }
};

class Ledger {
    Account *acct[2];
    int refused;
    long month_net;
public:
    Ledger(Account *a, Account *b) : refused(0), month_net(0L)
    {
        acct[0] = a;
        acct[1] = b;
    }
    void apply(const Op &op);
    int refusals() const { return refused; }
    long net_from_month_ends() const { return month_net; }
};

void Ledger::apply(const Op &op)
{
    int i;
    switch (op.kind) {
    case OP_DEPOSIT:
        acct[op.account]->deposit(op.cents);
        break;
    case OP_WITHDRAW:
        if (acct[op.account]->withdraw(op.cents) != 0)
            refused++;
        break;
    case OP_MONTH_END:
        for (i = 0; i < 2; i++)
            month_net += acct[i]->month_end();
        break;
    case OP_FREEZE:
        acct[op.account]->freeze();
        break;
    default:
        break;
    }
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-24s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

int main()
{
    int i;
    int n = (int)(sizeof(script) / sizeof(script[0]));
    Savings sav(0, 0L);
    Checking chk(1, 0L);
    Account *all[2];
    Ledger book(&sav, &chk);

    all[0] = &sav;
    all[1] = &chk;

    for (i = 0; i < n; i++)
        book.apply(script[i]);

    for (i = 0; i < 2; i++)
        printf("account %d %-9s %8ld cents\n", (int)all[i]->get_number(), (const char *)all[i]->kind(), (long)all[i]->get_balance());

    check("savings balance", sav.get_balance(), 73756L);
    check("checking balance", chk.get_balance(), -10000L);
    check("refused operations", book.refusals(), 2L);
    check("net from month ends", book.net_from_month_ends(), -4244L);
    check("script length", n, 13L);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
