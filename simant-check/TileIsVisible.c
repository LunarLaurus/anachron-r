{{extern int g_left, g_top;
#define LEFT g_left
#define TOP g_top
||extern int __far g_left, __far g_top;
#define LEFT g_left
#define TOP g_top
||struct point { int x, y; };
extern struct point __far g_origin;
#define LEFT g_origin.x
#define TOP g_origin.y
}}
extern int MapX, g_wide, g_high;

int __far TileIsVisible(int view, int x, int y)
{
    {{if (view == MapX && LEFT <= x && LEFT + g_wide > x && TOP <= y && TOP + g_high > y)
        return 1;
    return 0;||int r;
    if (view == MapX && LEFT <= x && LEFT + g_wide > x && TOP <= y && TOP + g_high > y)
        r = 1;
    else
        r = 0;
    return r;}}
}
