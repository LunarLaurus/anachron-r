int __far GImgSize(int left, int top, int right, int bottom)
{
    return (right - left + 8) / 8 * (bottom - top + 1) + 4;
}
