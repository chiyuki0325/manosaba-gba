#include "lcd_colors.h"
#include "bn_bg_palettes.h"
#include "bn_color.h"
#include "bn_sprite_palettes.h"

namespace manosaba
{
namespace
{
constexpr uint16_t lcd_colors[] = {
#include "lcd_colors.inc"
};

void compensate(bn::span<bn::color> colors)
{
    for (auto& color : colors)
        color.set_data(lcd_colors[color.data()]);
}
} // namespace

void set_lcd_compensation(bool enabled)
{
    auto effect = enabled ? compensate : nullptr;
    bn::bg_palettes::set_custom_effect(effect);
    bn::sprite_palettes::set_custom_effect(effect);
}
} // namespace manosaba
