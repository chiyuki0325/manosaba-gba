/* Actual ADV02 transition plus a controlled uncover/recover of its lower CG. */
#define main unused_smoke_main
#include "smoke_test.c"
#undef main
#include <mgba/internal/gba/gba.h>

static unsigned profile;
static unsigned metric(int index)
{
    return core->busRead32(core, profile + index * 4);
}
static unsigned image_command(unsigned bank, unsigned line, unsigned* target)
{
    unsigned commands = core->busRead32(core, bank + 4), events = core->busRead32(core, bank + 12);
    for (unsigned i = 0; i < core->busRead16(core, bank + 20); ++i)
        if (core->busRead16(core, events + i * 6 + 4) == line)
        {
            unsigned first = core->busRead16(core, events + i * 6), count = core->busRead16(core, events + i * 6 + 2);
            for (unsigned n = 0; n < count; ++n)
            {
                unsigned command = commands + (first + n) * 12;
                if (!core->busRead8(core, command + 8))
                {
                    *target = core->busRead8(core, command + 9);
                    return core->busRead32(core, command);
                }
            }
        }
    expect(0, "find source background image command");
    return 0;
}
static void top_palette(unsigned assets, unsigned image, const char* message)
{
    unsigned palette = core->busRead32(core, assets + image * 36 + 8);
    int matches = 0;
    for (int i = 1; i < 112; ++i)
        matches += core->busRead16(core, 0x05000000 + (112 + i) * 2) == core->busRead16(core, palette + i * 2);
    fprintf(stderr, "top image=%u palette_matches=%d/111\n", image, matches);
    expect(matches == 111, message);
}
static unsigned stage_player_at(unsigned bank)
{
    unsigned commands = core->busRead32(core, bank + 4), keys = core->busRead32(core, bank + 8);
    for (unsigned at = 0x02000000; at < 0x0203fff8; at += 4)
        if (core->busRead32(core, at) == keys && core->busRead32(core, at + 4) == commands)
            return at;
    expect(0, "locate stage player");
    return 0;
}
static void enter_adv(int ordinal)
{
    debug_boot();
    press(KEY_DOWN);
    press(KEY_A);
    for (int i = 0; i < ordinal / 6; ++i)
        press(KEY_RIGHT);
    for (int i = 0; i < ordinal % 6; ++i)
        press(KEY_DOWN);
    press(KEY_A);
}
// A single register sample misses mid-frame changes. Observe BG2 while
// mGBA draws each row so a transient restart cannot hide in a settled frame.
static void (*draw_row)(struct GBAVideoRenderer*, int);
static uint8_t tile_banks[160];
static void observe_row(struct GBAVideoRenderer* renderer, int y)
{
    struct GBA* gba = core->board;
    tile_banks[y] = (gba->memory.io[0x0c / 2] >> 2) & 3;
    draw_row(renderer, y);
}
static void adv08_bands(unsigned banks, const char* directory)
{
    enter_adv(227);
    expect(metric(4) == 250, "enter Act 2 chapter 5 ADV08");
    unsigned events = core->busRead32(core, banks + 250 * 24 + 12);
    struct GBAVideoRenderer* renderer = ((struct GBA*)core->board)->video.renderer;
    draw_row = renderer->drawScanline;
    renderer->drawScanline = observe_row;
    uint8_t exterior[160];
    unsigned checked = 0, groups = 0, line = 0;
    for (int f = 0; f < 4000 && line < 167; ++f)
    {
        core->setKeys(core, f % 32 < 3 ? KEY_A : 0);
        frames(1);
        line = core->busRead16(core, events + metric(5) * 6 + 4);
        if (line < 74)
            continue;
        if (!checked)
        {
            memcpy(exterior, tile_banks, sizeof exterior);
            expect(exterior[0] != exterior[159], "prison exterior uses both tile banks");
        }
        if (memcmp(exterior, tile_banks, sizeof exterior))
        {
            fprintf(stderr, "ADV08 line %u frame %d\n", line, f);
            screenshot(directory, "adv08-scanline-restart");
            expect(0, "actor uploads preserve every BG2 tile bank on the stationary exterior");
        }
        if (line >= 141 && line <= 161)
            ++groups;
        ++checked;
    }
    renderer->drawScanline = draw_row;
    core->setKeys(core, 0);
    expect(line == 167 && groups >= 300, "reach the dialogue after all five cast changes");
    printf("PASS: ADV08 stable BG2 banks for %u frames including %u group frames\n", checked, groups);
}
static void adv21_white_room(unsigned banks, const char* directory)
{
    enter_adv(152);
    expect(metric(4) == 167, "enter Act 2 chapter 1 ADV21");
    unsigned bank = banks + 167 * 24, events = core->busRead32(core, bank + 12);
    unsigned line = core->busRead16(core, events + 6 * metric(5) + 4);
    for (int i = 0; i < 160 && line < 307; ++i)
    {
        press(KEY_A);
        line = core->busRead16(core, events + 6 * metric(5) + 4);
    }
    expect(line == 307, "reach the tilted room after Hiro is struck");
    screenshot(directory, "adv21-white-room");
    // Hide only the wash. The same blurred, rotated image must remain underneath.
    unsigned wash;
    image_command(bank, 251, &wash);
    unsigned opacity = stage_player_at(bank) + 8 + 60 * wash + 16;
    unsigned alpha = core->busRead32(core, opacity);
    color_t washed[240 * 160];
    memcpy(washed, pixels, sizeof washed);
    core->busWrite32(core, opacity, 0);
    frames(180);
    for (int y = 20; y < 84; ++y)
        for (int x = 24; x < 216; ++x)
        {
            int i = y * 240 + x;
            for (int shift = 3; shift < 24; shift += 8)
                expect(((washed[i] >> shift) & 31) == (((pixels[i] >> shift) & 31) + 31) / 2,
                       "ADV21 white wash preserves the room geometry at half opacity");
        }
    core->busWrite32(core, opacity, alpha);
    frames(180);
    expect(!memcmp(pixels, washed, sizeof washed), "reapplying white restores the entire scene");
}
static void adv27_cutins(unsigned banks, const char* directory)
{
    enter_adv(101);
    expect(metric(4) == 109, "enter chapter 3 ADV27");
    unsigned bank = banks + 109 * 24, events = core->busRead32(core, bank + 12);
    unsigned stage = stage_player_at(bank), front, mask;
    image_command(bank, 163, &front);
    image_command(bank, 162, &mask);
    unsigned front_entity = stage + 8 + 60 * front, mask_entity = stage + 8 + 60 * mask;
    const unsigned stops[] = {170, 195, 219, 299, 314, 326, 506, 601};
    for (unsigned i = 0; i < sizeof stops / sizeof *stops; ++i)
    {
        unsigned line = core->busRead16(core, events + 6 * metric(5) + 4);
        for (int presses = 0; presses < 100 && line < stops[i]; ++presses)
        {
            if (line == 232)
                key_frames(KEY_A, 500); // Charge the execution button before returning to dialogue.
            press(KEY_A);
            line = core->busRead16(core, events + 6 * metric(5) + 4);
        }
        expect(line == stops[i], "reach ADV27 dialogue");
        char name[32];
        snprintf(name, sizeof name, "adv27-line-%u", line);
        screenshot(directory, name);
        if (line == 506 || line == 601)
        {
            // The court slot has been reused. Both close-ups frame Sherry's lit face on the right.
            int bright = 0;
            for (int y = 48; y < 80; ++y)
                for (int x = 155; x < 218; ++x)
                {
                    unsigned rgb = pixels[y * 240 + x];
                    bright += (rgb & 255) > 225 && ((rgb >> 8) & 255) > 175 && ((rgb >> 16) & 255) > 175;
                }
            expect(bright > 1000, "ADV27 close-up frames Sherry's face on the right");
            continue;
        }
        int split = line == 170 || line == 299 || line == 314;
        expect(core->busRead32(core, front_entity + 16) == (split ? 256u : 0u),
               "court foreground visible only during a split shot");
        expect(core->busRead32(core, mask_entity + 16) == (split ? 256u : 0u) &&
                   (!split || core->busRead16(core, mask_entity + 52) + 1 == core->busRead16(core, front_entity + 52)),
               "window clips the foreground, not the main background");
    }
    // The tilted close-up must cover the entire unrotated still beneath it.
    unsigned lower;
    image_command(bank, 586, &lower);
    uint32_t closeup = frame_hash();
    core->busWrite32(core, stage + 8 + 60 * lower + 16, 0);
    frames(180);
    expect(frame_hash() == closeup, "ADV27 close-up hides the lower CG even at the top left");
}
static void adv26_cutdown(unsigned banks, const char* directory)
{
    enter_adv(157);
    expect(metric(4) == 172, "enter Act 2 chapter 1 ADV26");
    unsigned bank = banks + 172 * 24, events = core->busRead32(core, bank + 12);
    unsigned stage = stage_player_at(bank), front, mask;
    image_command(bank, 44, &front);
    image_command(bank, 43, &mask);
    unsigned front_entity = stage + 8 + 60 * front, mask_entity = stage + 8 + 60 * mask;
    unsigned line = core->busRead16(core, events + 6 * metric(5) + 4);
    for (int presses = 0; presses < 100 && line < 51; ++presses)
    {
        press(KEY_A);
        line = core->busRead16(core, events + 6 * metric(5) + 4);
    }
    expect(line == 51, "reach ADV26 split dialogue");
    expect(core->busRead32(core, front_entity + 16) == 256u, "ADV26 foreground visible during split");
    for (int presses = 0; presses < 100 && line < 63; ++presses)
    {
        press(KEY_A);
        line = core->busRead16(core, events + 6 * metric(5) + 4);
    }
    expect(line == 63, "advance past ADV26 split");
    expect(core->busRead32(core, front_entity + 16) == 0u && core->busRead32(core, mask_entity + 16) == 0u,
           "ADV26 foreground exits with its window");
    screenshot(directory, "adv26-after-split");
    int held = 0;
    for (int presses = 0; presses < 200 && line < 188; ++presses)
    {
        if (line >= 167 && line < 188 && !held)
        {
            key_frames(KEY_A, 500);
            held = 1;
            line = core->busRead16(core, events + 6 * metric(5) + 4);
        }
        if (line >= 188)
            break;
        press(KEY_A);
        line = core->busRead16(core, events + 6 * metric(5) + 4);
    }
    expect(line == 188, "reach ADV26 execution announcement");
    expect(core->busRead32(core, front_entity + 16) == 0u, "ADV26 foreground stays out of execution");
    screenshot(directory, "adv26-execution");
}
int main(int argc, char** argv)
{
    expect(argc == 4, "ROM output graphics_profile");
    profile = strtoul(argv[3], NULL, 16);
    core = mCoreFind(argv[1]);
    expect(core && core->init(core), "initialize mGBA");
    mCoreInitConfig(core, NULL);
    mCoreConfigSetDefaultIntValue(&core->config, "skipBios", 1);
    mCoreConfigSetDefaultIntValue(&core->config, "logLevel", mLOG_FATAL | mLOG_ERROR);
    struct mStandardLogger logger;
    mStandardLoggerInit(&logger);
    mStandardLoggerConfig(&logger, &core->config);
    mLogSetDefaultLogger(&logger.d);
    mCoreLoadConfig(core);
    core->setVideoBuffer(core, pixels, 240);
    expect(mCoreLoadFile(core, argv[1]), "load ROM");
    debug_boot();
    press(KEY_DOWN);
    press(KEY_A);
    press(KEY_DOWN);
    press(KEY_A);
    for (int i = 0; i < 80 && metric(5) < 35; ++i)
        press(KEY_A);
    expect(metric(4) == 1 && metric(5) == 35, "reach ADV02 prison dialogue at source line 80");
    screenshot(argv[2], "adv02-prison");
    unsigned banks = elf_symbol("_ZN8manosaba14graphics_banksE"), assets = elf_symbol("_ZN8manosaba14graphic_assetsE");
    expect(banks && assets, "resolve matching graphics descriptors");
    unsigned bank = banks + 24;
    unsigned room_slot, cg_slot, room = image_command(bank, 75, &room_slot), cg = image_command(bank, 28, &cg_slot);
    top_palette(assets, room, "new prison background replaces the old CG");
    unsigned stage = stage_player_at(bank);
    // Hide only the covering background; the old CG must still be recoverable.
    core->busWrite32(core, stage + 8 + room_slot * 60 + 16, 0);
    frames(180);
    top_palette(assets, cg, "covered CG returns when the upper background is hidden");
    screenshot(argv[2], "adv02-uncovered-cg");
    core->busWrite32(core, stage + 8 + room_slot * 60 + 16, 256);
    frames(180);
    top_palette(assets, room, "room returns after covering the CG again");
    screenshot(argv[2], "adv02-prison-restored");
    uint32_t restored = frame_hash();
    press(KEY_START);
    press(KEY_B);
    expect(frame_hash() == restored, "pause return preserves the corrected background and dialogue");
    puts("PASS: real ADV02 background switch, covered-layer recovery and re-cover");
    adv08_bands(banks, argv[2]);
    adv21_white_room(banks, argv[2]);
    puts("PASS: ADV21 half-white overlay on the tilted room");
    adv27_cutins(banks, argv[2]);
    puts("PASS: ADV27 court cut-ins, picnic, Warden and rotated close-up");
    adv26_cutdown(banks, argv[2]);
    puts("PASS: ADV26 split foreground exits with its window");
    mCoreConfigDeinit(&core->config);
    core->deinit(core);
    mLogSetDefaultLogger(NULL);
    mStandardLoggerDeinit(&logger);
    return 0;
}
