/* corpus: three-vector and 3x3 matrix classes with arithmetic operators, in float
   exercises: member and friend operator overloads, float arithmetic, array members inside classes, objects returned by value, nested loops over 2-D arrays
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>

/* All test values are small dyadic numbers or integers, so float results are exact
   at any precision the compiler keeps in registers. */
class Vec3 {
    float v[3];
public:
    Vec3() { v[0] = 0.0f; v[1] = 0.0f; v[2] = 0.0f; }
    Vec3(float x, float y, float z) { v[0] = x; v[1] = y; v[2] = z; }
    float &operator[](int i) { return v[i]; }
    float operator[](int i) const { return v[i]; }
    Vec3 operator+(const Vec3 &o) const { return Vec3(v[0] + o.v[0], v[1] + o.v[1], v[2] + o.v[2]); }
    Vec3 operator-(const Vec3 &o) const { return Vec3(v[0] - o.v[0], v[1] - o.v[1], v[2] - o.v[2]); }
    Vec3 operator-() const { return Vec3(-v[0], -v[1], -v[2]); }
    Vec3 operator*(float s) const { return Vec3(v[0] * s, v[1] * s, v[2] * s); }
    friend Vec3 operator*(float s, const Vec3 &a) { return a * s; }
    Vec3 &operator+=(const Vec3 &o)
    {
        v[0] += o.v[0];
        v[1] += o.v[1];
        v[2] += o.v[2];
        return *this;
    }
    int operator==(const Vec3 &o) const
    {
        return v[0] == o.v[0] && v[1] == o.v[1] && v[2] == o.v[2];
    }
    float dot(const Vec3 &o) const { return v[0] * o.v[0] + v[1] * o.v[1] + v[2] * o.v[2]; }
    Vec3 cross(const Vec3 &o) const
    {
        return Vec3(v[1] * o.v[2] - v[2] * o.v[1],
                    v[2] * o.v[0] - v[0] * o.v[2],
                    v[0] * o.v[1] - v[1] * o.v[0]);
    }
    float length2() const { return dot(*this); }
};

class Mat3 {
    float m[3][3];
public:
    Mat3()
    {
        int r;
        int c;
        for (r = 0; r < 3; r++)
            for (c = 0; c < 3; c++)
                m[r][c] = 0.0f;
    }
    static Mat3 identity();
    float at(int r, int c) const { return m[r][c]; }
    void set(int r, int c, float x) { m[r][c] = x; }
    Mat3 operator*(const Mat3 &o) const;
    Vec3 operator*(const Vec3 &x) const;
    Mat3 transposed() const;
    float determinant() const;
};

Mat3 Mat3::identity()
{
    Mat3 r;
    int i;
    for (i = 0; i < 3; i++)
        r.m[i][i] = 1.0f;
    return r;
}

Mat3 Mat3::operator*(const Mat3 &o) const
{
    Mat3 r;
    int i;
    int j;
    int k;
    for (i = 0; i < 3; i++)
        for (j = 0; j < 3; j++) {
            float s = 0.0f;
            for (k = 0; k < 3; k++)
                s += m[i][k] * o.m[k][j];
            r.m[i][j] = s;
        }
    return r;
}

Vec3 Mat3::operator*(const Vec3 &x) const
{
    Vec3 r;
    int i;
    int j;
    for (i = 0; i < 3; i++) {
        float s = 0.0f;
        for (j = 0; j < 3; j++)
            s += m[i][j] * x[j];
        r[i] = s;
    }
    return r;
}

Mat3 Mat3::transposed() const
{
    Mat3 r;
    int i;
    int j;
    for (i = 0; i < 3; i++)
        for (j = 0; j < 3; j++)
            r.m[j][i] = m[i][j];
    return r;
}

/* Expansion along the first row. */
float Mat3::determinant() const
{
    return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
         - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
         + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
}

/* -0.0 would print as "-0.00"; adding it back as +0.0 avoids that */
static double tidy(float x)
{
    double d = (double)x;
    if (d == 0.0)
        d = 0.0;
    return d;
}

static void show_vec(const char *name, const Vec3 &v)
{
    printf("%-10s (%7.2f %7.2f %7.2f)\n", name, tidy(v[0]), tidy(v[1]), tidy(v[2]));
}

static void show_mat(const char *name, const Mat3 &m)
{
    int r;
    int c;
    printf("%s\n", name);
    for (r = 0; r < 3; r++) {
        printf(" ");
        for (c = 0; c < 3; c++)
            printf(" %7.2f", tidy(m.at(r, c)));
        printf("\n");
    }
}

static int fails;

static void expect_vec(const char *name, const Vec3 &got, float x, float y, float z)
{
    int ok = got[0] == x && got[1] == y && got[2] == z;
    show_vec(name, got);
    if (!ok) {
        printf("%-10s BAD\n", "");
        fails++;
    }
}

static void expect_float(const char *name, float got, float want)
{
    printf("%-10s %.2f (want %.2f)%s\n", name, tidy(got), tidy(want), got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

int main()
{
    int r;
    int c;
    Vec3 a(1.0f, 2.0f, 3.0f);
    Vec3 b(4.0f, -1.0f, 0.5f);
    Vec3 sum;
    Mat3 rot;
    Mat3 m;
    Mat3 mm;
    Mat3 mtm;
    Mat3 id = Mat3::identity();

    expect_vec("a+b", a + b, 5.0f, 1.0f, 3.5f);
    expect_vec("a-b", a - b, -3.0f, 3.0f, 2.5f);
    expect_vec("0.5*a", 0.5f * a, 0.5f, 1.0f, 1.5f);
    expect_vec("-b", -b, -4.0f, 1.0f, -0.5f);
    expect_float("a.b", a.dot(b), 3.5f);
    expect_vec("a x b", a.cross(b), 4.0f, 11.5f, -9.0f);
    expect_float("|a|^2", a.length2(), 14.0f);

    sum = a;
    sum += b;
    printf("a+=b equals a+b: %s\n", (sum == a + b) ? "yes" : "no");
    if (!(sum == a + b))
        fails++;

    /* rotation by 90 degrees about z, built from exact integers */
    rot.set(0, 0, 0.0f);
    rot.set(0, 1, -1.0f);
    rot.set(1, 0, 1.0f);
    rot.set(1, 1, 0.0f);
    rot.set(2, 2, 1.0f);
    expect_vec("rot*x", rot * Vec3(1.0f, 0.0f, 0.0f), 0.0f, 1.0f, 0.0f);
    expect_vec("rot*a", rot * a, -2.0f, 1.0f, 3.0f);

    m.set(0, 0, 1.0f);
    m.set(0, 1, 2.0f);
    m.set(1, 1, 1.0f);
    m.set(2, 2, 2.0f);
    mm = m * m;
    show_mat("m*m", mm);
    expect_float("m*m[0][1]", mm.at(0, 1), 4.0f);
    expect_float("m*m[2][2]", mm.at(2, 2), 4.0f);
    expect_float("det m", m.determinant(), 2.0f);
    show_mat("m transposed", m.transposed());

    mtm = m.transposed() * m;
    show_mat("m^T m", mtm);
    expect_float("m^T m[0][1]", mtm.at(0, 1), 2.0f);
    expect_float("m^T m[1][1]", mtm.at(1, 1), 5.0f);
    expect_float("m^T m[2][2]", mtm.at(2, 2), 4.0f);

    /* the identity leaves every entry of m unchanged */
    int same = 1;
    for (r = 0; r < 3; r++)
        for (c = 0; c < 3; c++)
            if (m.at(r, c) != (m * id).at(r, c))
                same = 0;
    printf("identity keeps m: %s\n", same ? "yes" : "no");
    if (!same)
        fails++;

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
