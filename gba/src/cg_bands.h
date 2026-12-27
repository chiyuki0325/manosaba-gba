#pragma once
#include "bn_affine_bg_ptr.h"
#include "bn_affine_bg_tiles_ptr.h"

namespace manosaba
{
struct cg_bands
{
    uint16_t columns;
    uint8_t split, prefer_regular;
    int16_t closeup_angle;
    uint16_t literal_offset;
    uint16_t refs[512];

    static const cg_bands* find(int image, int angle = 0);
    void expand_map(int width) const;
    void decode(int image, int first, int count, bn::tile* destination, unsigned palette_offset) const;
    void position(const bn::affine_bg_ptr& bg, const bn::affine_bg_tiles_ptr& bottom) const;
    static void stop();
    static void protect(const bn::affine_bg_tiles_ptr& bottom);
};
} // namespace manosaba
