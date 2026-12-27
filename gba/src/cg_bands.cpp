#include "cg_bands.h"
#include "graphics_decode.h"
#include "video_upload.h"
#include "bn_affine_bg_map_ptr.h"
#include "bn_affine_bg_mat_attributes.h"
#include "bn_hdma.h"
#include <cstring>

extern "C" const uint32_t cg_band_offsets[], background_band_offsets[];
namespace manosaba
{
const cg_bands* cg_bands::find(int image, int angle)
{
    if (graphic_assets[image].kind != graphic_kind::bg)
        return nullptr;
    auto* regular = regular_graphic(image);
    // The gallery is indexed by CG rank. Room pictures use the original asset
    // index so a room never qualifies as a CG for camera or gallery logic.
    auto* table = regular ? cg_band_offsets : background_band_offsets;
    unsigned offset = table[regular ? regular - graphic_regular_images : image];
    if (!offset)
        return nullptr;
    auto* view = reinterpret_cast<const cg_bands*>(reinterpret_cast<const uint8_t*>(table) + offset);
    if (!angle)
        return view;
    if (angle != view->closeup_angle * 256)
        return nullptr;
    return reinterpret_cast<const cg_bands*>(reinterpret_cast<const uint8_t*>(view + 1) + view->columns * 20);
}

void cg_bands::expand_map(int width) const
{
    std::memset(graphic_map_cells, 0, sizeof(graphic_map_cells));
    auto* map = reinterpret_cast<const uint8_t*>(this + 1);
    for (int y = 0; y < 20; ++y)
        std::memcpy(graphic_map_cells + (22 + y) * 64 + (512 - width) / 16, map + y * columns, columns);
}

void cg_bands::decode(int image, int first, int count, bn::tile* destination, unsigned palette_offset) const
{
    auto* extra = reinterpret_cast<const uint8_t*>(this) + literal_offset;
    auto* tiles = graphic_assets[image].variants[0].tiles;
    auto* out = reinterpret_cast<uint32_t*>(destination);
    for (int i = first; i < first + count; ++i)
    {
        unsigned ref = refs[i], index = ref & 1023;
        const uint8_t* source =
            index >= 512 ? extra + (index - 512) * 64 : graphics_bytes + (tiles[index] & 0x7fffffff);
        if (!(ref & 3072) && (!palette_offset || !(ref & 4096)))
        {
            auto* words = reinterpret_cast<const uint32_t*>(source);
            for (int w = 0; w < 16; ++w)
                *out++ = words[w] + palette_offset * 0x01010101;
        }
        else
        {
            unsigned flip = (ref & 1024 ? 7 : 0) | (ref & 2048 ? 56 : 0);
            auto* pixels = reinterpret_cast<uint8_t*>(out);
            for (int p = 0; p < 64; ++p)
            {
                unsigned color = source[p ^ flip];
                pixels[p] = color ? color + palette_offset : 0;
            }
            out += 16;
        }
    }
}

void cg_bands::position(const bn::affine_bg_ptr& bg, const bn::affine_bg_tiles_ptr& bottom) const
{
    // Mode 1 assigns its only affine background to BG2. Both banks use
    // the same 64x64 map. Match the actual Q8 hardware sampling coordinate.
    const auto& matrix = bg.mat_attributes();
    int y = matrix.dy_register_value(), step = matrix.pd_register_value();
    int seam = (176 + split * 8) * 256;
    unsigned common = (2 << 14) | (bg.map().id() << 8) | bg.priority();
    unsigned upper = common | (bg.tiles().cbb() << 2), lower = common | (bottom.cbb() << 2);
    auto* rows = video_upload::scanlines();
    // Butano seeds line 0 from the last entry before arming HBlank DMA.
    rows[159] = y < seam ? upper : lower;
    for (int i = 0; i < 159; ++i)
    {
        y += step;
        rows[i] = y < seam ? upper : lower;
    }
    // DMA0 carries just one halfword per line. DMA3 remains available for
    // tile uploads without restarting this table during visible scanlines.
    bn::hdma::high_priority_start(bn::span<const uint16_t>(rows, 160), *reinterpret_cast<uint16_t*>(0x0400000c));
}

void cg_bands::stop()
{
    bn::hdma::high_priority_stop();
}

void cg_bands::protect(const bn::affine_bg_tiles_ptr& bottom)
{
    video_upload::protect(bottom.vram()->data(), 16384);
}
} // namespace manosaba
