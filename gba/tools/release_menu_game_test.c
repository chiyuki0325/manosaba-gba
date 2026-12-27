/* Formal-build navigation through real keys; no debug hotkey or demo entry. */
#define main unused_smoke_main
#include "smoke_test.c"
#undef main
#include "../src/home_runtime.h"
#include "../src/music_room_runtime.h"
static unsigned home_address, save_address, room_address;
static home_runtime_profile home(void)
{
    home_runtime_profile p;
    for (unsigned i = 0; i < sizeof(p) / 4; ++i)
        ((uint32_t*)&p)[i] = core->busRead32(core, home_address + 4 * i);
    return p;
}
static void tap(unsigned keys)
{
    core->setKeys(core, keys);
    frames(3);
    core->setKeys(core, 0);
    frames(100);
}
static void check_guide(const char* out)
{
    tap(KEY_UP);
    tap(KEY_UP);
    expect(home().selected == 4, "guide sits between music and options");
    uint32_t menu = frame_hash();
    screenshot(out, "guide-menu");
    tap(KEY_A);
    expect(home().page == 3 && home().selected == 0, "guide opens on dialogue controls");
    uint32_t first = frame_hash();
    screenshot(out, "guide-1");
    tap(KEY_RIGHT);
    uint32_t second = frame_hash();
    screenshot(out, "guide-2");
    tap(KEY_RIGHT);
    uint32_t third = frame_hash();
    screenshot(out, "guide-3");
    expect(first != second && second != third && first != third, "all three guide pages are distinct");
    tap(KEY_RIGHT);
    expect(frame_hash() == first, "right wraps to the first guide page");
    tap(KEY_LEFT);
    expect(frame_hash() == third, "left wraps to the last guide page");
    tap(KEY_B);
    expect(home().page == 1 && home().selected == 4 && frame_hash() == menu, "B restores guide row and menu pixels");
}
static void options(unsigned direction)
{
    tap(direction);
    tap(KEY_A);
    expect(home().page == 2 && home().selected == 0, "formal options open at dialogue speed");
}
static void check_options(const char* out)
{
    for (unsigned i = 1; i <= 6; ++i)
    {
        tap(KEY_DOWN);
        expect(home().selected == i % 6, "six settings wrap without a debug row");
    }
    tap(KEY_UP);
    expect(home().selected == 5, "up wraps to LCD compensation");
    uint32_t original = frame_hash();
    screenshot(out, "options-original");
    tap(KEY_RIGHT);
    uint32_t corrected = frame_hash();
    // Home palette entry 7 is neutral RGB(1,1,1). Check palette RAM, independent of the label.
    expect(core->busRead16(core, 0x0500000e) == 0x0c63, "LCD correction lifts near-black gray");
    screenshot(out, "options-lcd");
    tap(KEY_LEFT);
    expect(frame_hash() == original, "disabling LCD compensation restores every pixel");
    tap(KEY_A);
    expect(frame_hash() == corrected, "A enables the same correction without accumulating it");
    tap(KEY_B);
    frames(180);
    core->reset(core);
    wait_for_title();
    tap(KEY_A);
    options(KEY_UP);
    tap(KEY_UP);
    expect(frame_hash() == corrected, "LCD compensation survives reset");
    tap(KEY_UP);
    expect(home().selected == 4, "branch hints stay in row five");
    tap(KEY_A);
    tap(KEY_START);
    expect(home().page == 2 && home().selected == 4, "A and Start do not open debug from options");
    tap(KEY_RIGHT);
    expect(!home().hints, "branch hints setting remains usable");
    tap(KEY_LEFT);
    expect(home().hints, "branch hints can be restored");
}
int main(int argc, char** argv)
{
    expect(argc == 3, "release ROM screenshot_directory");
    expect(!elf_symbol("debug_hotkey"), "release has no debug hotkey symbol");
    home_address = elf_symbol("home_runtime");
    save_address = elf_symbol("save_runtime");
    room_address = elf_symbol("music_room_runtime");
    expect(home_address && save_address && room_address, "formal runtime profiles");
    core = mCoreFind(argv[1]);
    expect(core && core->init(core), "mGBA init");
    mCoreInitConfig(core, 0);
    mCoreConfigSetDefaultIntValue(&core->config, "skipBios", 1);
    mCoreConfigSetDefaultIntValue(&core->config, "logLevel", mLOG_FATAL | mLOG_ERROR);
    struct mStandardLogger logger;
    mStandardLoggerInit(&logger);
    mStandardLoggerConfig(&logger, &core->config);
    mLogSetDefaultLogger(&logger.d);
    mCoreLoadConfig(core);
    core->setVideoBuffer(core, pixels, 240);
    expect(mCoreLoadFile(core, argv[1]), "load ROM");
    core->reset(core);
    wait_for_title();
    tap(KEY_START);
    tap(KEY_B);
    tap(KEY_L | KEY_R);
    expect(home().page == 0, "title ignores debug/menu shortcuts");
    tap(KEY_A);
    check_guide(argv[2]);
    options(KEY_DOWN);
    check_options(argv[2]);
    screenshot(argv[2], "options-release");
    tap(KEY_B);
    for (int i = 0; i < 3; ++i)
    {
        tap(KEY_DOWN);
    }
    tap(KEY_A);
    frames(120);
    expect(core->busRead32(core, room_address), "formal music room is retained");
    tap(KEY_START);
    expect(core->busRead32(core, room_address), "music room Start cannot open demo");
    tap(KEY_B);
    expect(home().page == 1 && home().selected == 3, "music room returns to main menu");
    tap(KEY_UP);
    tap(KEY_A);
    frames(120);
    tap(KEY_START);
    tap(KEY_B);
    expect(home().page == 1 && home().selected == 2, "gallery returns to main menu without demo");
    tap(KEY_UP);
    tap(KEY_A);
    tap(KEY_B);
    expect(home().page == 1 && home().selected == 1, "load returns to main menu");
    tap(KEY_UP);
    tap(KEY_A);
    frames(240);
    tap(KEY_START);
    frames(120);
    expect(core->busRead32(core, save_address) == 2, "new game has normal pause menu");
    for (int i = 0; i < 3; ++i)
    {
        tap(KEY_DOWN);
    }
    tap(KEY_A);
    expect(home().page == 2, "pause settings open formal options");
    screenshot(argv[2], "pause-options-release");
    tap(KEY_UP);
    tap(KEY_A);
    expect(core->busRead16(core, 0x0500000e) == 0x0421, "pause settings restore the original palette");
    tap(KEY_B);
    tap(KEY_B);
    frames(60);
    expect(core->busRead32(core, save_address) != 2, "settings and pause return to story");
    screenshot(argv[2], "story-release");
    puts("PASS: three guide pages, six settings, LCD correction and reset; title, music, gallery, load and pause");
    mCoreConfigDeinit(&core->config);
    core->deinit(core);
    mLogSetDefaultLogger(0);
    mStandardLoggerDeinit(&logger);
    return 0;
}
