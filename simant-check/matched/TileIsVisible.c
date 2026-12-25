struct point { int x, y; };
extern struct point __far MapPnt;
extern int MapPlane, editWidth, editHeight;

int __far TileIsVisible(int plane, int x, int y)
{
    int visible;

    if (plane == MapPlane && MapPnt.x <= x && MapPnt.x + editWidth > x &&
        MapPnt.y <= y && MapPnt.y + editHeight > y)
        visible = 1;
    else
        visible = 0;
    return visible;
}
