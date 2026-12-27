// Host audit. Replay the same two reading speeds as graphics_budget_scan.cpp.
// The scan uses the compiled timeline, including inherited camera transforms.
#include "graphics_data.h"
#include "stage_player.h"
#include <algorithm>
#include <cstdio>
#include <vector>
using namespace manosaba;
int main()
{
    std::vector<bool> cg(graphic_asset_count);
    for (int i = 0; i < graphic_regular_count; i++)
        cg[graphic_regular_images[i].image] = true;
    for (int b = 0; b < graphics_bank_count; b++)
    {
        auto& bank = graphics_banks[b];
        int lines;
        scanf("%d", &lines);
        std::vector<int> texts(lines);
        for (auto& line : texts)
            scanf("%d", &line);
        for (int dwell : {36, 180})
        {
            stage_player vm(bank.keys, bank.commands);
            vm.reset(bank.keys, bank.commands);
            int serial[stage_entity_count] = {};
            for (int i = 0; i < bank.event_count; i++)
            {
                auto& event = bank.events[i];
                for (int j = 0; j < event.count; j++)
                {
                    auto& cmd = bank.commands[event.first + j];
                    if (cmd.kind == stage_kind::image)
                        serial[cmd.target] = event.source_line;
                }
                vm.apply(event);
                auto sample = [&]
                {
                    int top = -1;
                    for (int j = 3; j < stage_camera; j++)
                    {
                        auto& e = vm.entity(j);
                        if (e.image >= 0 && e.get(stage_property::opacity) > 0 &&
                            (graphic_assets[e.image].kind == graphic_kind::bg ||
                             graphic_assets[e.image].kind == graphic_kind::solid) &&
                            (top < 0 || vm.entity(top).order <= e.order))
                            top = j;
                    }
                    if (top < 0)
                        return;
                    auto& e = vm.entity(top);
                    if (!cg[e.image])
                        return;
                    auto& cam = vm.entity(stage_camera);
                    int scale = e.get(stage_property::scale) * cam.get(stage_property::scale) / 256,
                        angle = background_angle(e, cam);
                    if (scale >= 512)
                        printf("%d,%d,%d,%d,%d,%d\n", b, serial[top], e.image, scale, angle,
                               e.get(stage_property::blur));
                };
                sample();
                for (int f = 0; vm.blocked() && f < 3600; f++)
                {
                    vm.tick();
                    sample();
                }
                if (std::find(texts.begin(), texts.end(), event.source_line) != texts.end())
                {
                    int f = 0;
                    for (; f < dwell && vm.animating(); f++)
                    {
                        vm.tick();
                        sample();
                    }
                    if (f < dwell)
                        vm.tick(dwell - f);
                }
            }
        }
    }
}
