/* corpus: own dynamic array, fixed ring buffer, merge sort, fold and binary search as templates
   exercises: class template instantiation over int, double and char, non-type template parameters, recursive function templates, copy and assignment of heap-owning objects
   needs: cxx98
   bits: 32 */

#include <stdio.h>
#include <string.h>
#include <vector>
#include <algorithm>

template <class T>
class Array {
public:
    Array() : data_(0), size_(0), cap_(0) {}
    Array(const Array &o) : data_(0), size_(0), cap_(0) {
        unsigned i;
        Reserve(o.size_);
        for (i = 0; i < o.size_; ++i) data_[i] = o.data_[i];
        size_ = o.size_;
    }
    Array &operator=(const Array &o) {
        if (this != &o) {
            Array tmp(o);
            Swap(tmp);
        }
        return *this;
    }
    ~Array() { delete[] data_; }

    void Push(const T &v) {
        if (size_ == cap_) Reserve(cap_ ? cap_ * 2 : 4);
        data_[size_++] = v;
    }
    unsigned Size() const { return size_; }
    T &operator[](unsigned i) { return data_[i]; }
    const T &operator[](unsigned i) const { return data_[i]; }
    T *Data() { return data_; }

private:
    void Reserve(unsigned n) {
        if (n <= cap_) return;
        T *nd = new T[n];
        unsigned i;
        for (i = 0; i < size_; ++i) nd[i] = data_[i];
        delete[] data_;
        data_ = nd;
        cap_ = n;
    }
    void Swap(Array &o) {
        T *td = data_;
        data_ = o.data_;
        o.data_ = td;
        unsigned t = size_;
        size_ = o.size_;
        o.size_ = t;
        t = cap_;
        cap_ = o.cap_;
        o.cap_ = t;
    }
    T *data_;
    unsigned size_;
    unsigned cap_;
};

/* the capacity is part of the type, so the queue never touches the heap */
template <class T, unsigned N>
class Ring {
public:
    Ring() : head_(0), count_(0) {}
    bool Put(const T &v) {
        if (count_ == N) return false;
        buf_[(head_ + count_) % N] = v;
        ++count_;
        return true;
    }
    bool Get(T &out) {
        if (count_ == 0) return false;
        out = buf_[head_];
        head_ = (head_ + 1) % N;
        --count_;
        return true;
    }
    unsigned Count() const { return count_; }
private:
    T buf_[N];
    unsigned head_;
    unsigned count_;
};

/* stable: equal keys keep their order, the merge takes the left run first on ties */
template <class T, class Cmp>
void MergeSort(T *a, T *tmp, unsigned n, Cmp cmp) {
    if (n < 2) return;
    unsigned half = n / 2;
    unsigned i = 0, j = half, k = 0;
    MergeSort(a, tmp, half, cmp);
    MergeSort(a + half, tmp, n - half, cmp);
    while (i < half && j < n) {
        if (cmp(a[j], a[i])) tmp[k++] = a[j++];
        else tmp[k++] = a[i++];
    }
    while (i < half) tmp[k++] = a[i++];
    while (j < n) tmp[k++] = a[j++];
    for (k = 0; k < n; ++k) a[k] = tmp[k];
}

template <class T, class Acc, class Op>
Acc Fold(const Array<T> &arr, Acc init, Op op) {
    Acc acc = init;
    unsigned i;
    for (i = 0; i < arr.Size(); ++i) acc = op(acc, arr[i]);
    return acc;
}

/* returns the lowest index whose element is not less than key, or -1 if none matches */
template <class T>
int BinarySearch(const T *a, unsigned n, const T &key) {
    unsigned lo = 0, hi = n, mid;
    while (lo < hi) {
        mid = lo + (hi - lo) / 2;
        if (a[mid] < key) lo = mid + 1;
        else hi = mid;
    }
    if (lo < n && !(key < a[lo])) return (int)lo;
    return -1;
}

struct Ascending {
    bool operator()(int a, int b) const { return a < b; }
};

struct Descending {
    bool operator()(int a, int b) const { return a > b; }
};

struct AddInt {
    int operator()(int acc, int v) const { return acc + v; }
};

struct AddDouble {
    double operator()(double acc, double v) const { return acc + v; }
};

struct MaxChar {
    char operator()(char acc, char v) const { return v > acc ? v : acc; }
};

static int g_failures = 0;

static void Check(const char *what, bool ok) {
    printf("  %-34s %s\n", what, ok ? "pass" : "FAIL");
    if (!ok) ++g_failures;
}

int main() {
    int i;
    unsigned u;

    /* values 7*i mod 101 for i below 100 are distinct and miss exactly 94 */
    Array<int> nums;
    for (i = 0; i < 100; ++i) nums.Push((i * 7) % 101);
    printf("array size after 100 pushes: %u\n", nums.Size());
    Check("size is 100", nums.Size() == 100);

    int loopSum = 0;
    for (i = 0; i < 100; ++i) loopSum += (i * 7) % 101;
    int foldSum = Fold(nums, 0, AddInt());
    printf("sum by loop %d, by fold %d, literal 4956\n", loopSum, foldSum);
    Check("fold matches loop", loopSum == foldSum);
    Check("fold matches literal", foldSum == 4956);

    Array<int> copy(nums);
    copy[0] = -1;
    Check("copy is independent", nums[0] == 0 && copy[0] == -1);

    Array<int> assigned;
    assigned.Push(42);
    assigned = copy;
    Check("assignment replaces contents", assigned.Size() == 100 && assigned[99] == copy[99]);

    /* sort the scratch copy in each direction, keep nums for the search */
    Array<int> scratch(nums);
    MergeSort(scratch.Data(), nums.Data(), scratch.Size(), Descending());
    printf("descending: first %d, tenth %d, last %d\n", scratch[0], scratch[9], scratch[99]);
    Check("descending literals", scratch[0] == 100 && scratch[9] == 90 && scratch[99] == 0);

    Array<int> asc(nums);
    Array<int> work(nums);
    MergeSort(asc.Data(), work.Data(), asc.Size(), Ascending());
    std::vector<int> ref(nums.Size());
    for (u = 0; u < nums.Size(); ++u) ref[u] = nums[u];
    std::sort(ref.begin(), ref.end());
    bool same = true;
    for (u = 0; u < asc.Size(); ++u) if (asc[u] != ref[u]) same = false;
    Check("merge sort agrees with std::sort", same);

    printf("search: 50 -> %d, 94 -> %d, 95 -> %d, 100 -> %d\n",
           BinarySearch(asc.Data(), asc.Size(), 50),
           BinarySearch(asc.Data(), asc.Size(), 94),
           BinarySearch(asc.Data(), asc.Size(), 95),
           BinarySearch(asc.Data(), asc.Size(), 100));
    Check("search literals",
          BinarySearch(asc.Data(), asc.Size(), 50) == 50 &&
          BinarySearch(asc.Data(), asc.Size(), 94) == -1 &&
          BinarySearch(asc.Data(), asc.Size(), 95) == 94 &&
          BinarySearch(asc.Data(), asc.Size(), 100) == 99);

    /* doubles: halves of 1..10 sum to exactly 27.5 */
    Array<double> halves;
    for (i = 1; i <= 10; ++i) halves.Push(0.5 * i);
    double hsum = Fold(halves, 0.0, AddDouble());
    printf("sum of halves %.2f\n", hsum);
    Check("double fold is exact", hsum == 27.5);

    /* chars: largest character in a string */
    Array<char> letters;
    const char *text = "ring buffer";
    for (u = 0; u < strlen(text); ++u) letters.Push(text[u]);
    char top = Fold(letters, (char)0, MaxChar());
    printf("largest character in \"%s\" is '%c'\n", text, top);
    Check("char fold finds 'u'", top == 'u');

    /* ring of four: the fifth put must be refused */
    Ring<int, 4> ring;
    bool putOk[5];
    for (i = 0; i < 5; ++i) putOk[i] = ring.Put(i + 1);
    Check("fifth put is refused", putOk[3] && !putOk[4] && ring.Count() == 4);
    int got = 0, first = 0;
    ring.Get(got);
    first = got;
    ring.Put(9);
    printf("ring: first out %d, now holds %u items\n", first, ring.Count());
    Check("ring wraps around", first == 1 && ring.Count() == 4);
    int rest[4];
    unsigned drained = 0;
    while (ring.Get(got)) rest[drained++] = got;
    printf("ring drained %u items ending with %d\n", drained, rest[drained - 1]);
    Check("ring drain order", drained == 4 && rest[0] == 2 && rest[3] == 9);

    printf("%d check(s) failed\n", g_failures);
    return g_failures ? 1 : 0;
}
