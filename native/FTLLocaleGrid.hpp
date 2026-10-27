#pragma once
#include <algorithm>
#include <stdexcept>

struct FTLLocalePosition { int x, y, column, row, rowsInColumn; };

inline FTLLocalePosition FTLLocaleGridPosition(int index, int count) {
    if (count <= 16 || count > 32 || index < 0 || index >= count)
        throw std::invalid_argument("Locale grid requires 17-32 explicit native entries");
    int rows = (count + 1) / 2;
    int column = index / rows, row = index % rows;
    int inColumn = std::min(rows, count - column * rows);
    int top = 360 - (inColumn * 37 + 9) / 2;
    return {336 + column * 320 + 17, top + 17 + row * 37, column, row, inColumn};
}
