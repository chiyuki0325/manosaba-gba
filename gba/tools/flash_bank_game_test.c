// Drive the actual Thumb Flash routines with the opposite cartridge bank selected.
#define main unused_smoke_main
#include "smoke_test.c"
#undef main
#include <mgba/core/rewind.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/gba.h>

static void exercise_flash(void)
{
    unsigned erase = elf_symbol("_ZN8manosaba12flash_driver5eraseEj");
    unsigned program = elf_symbol("_ZN8manosaba12flash_driver7programEjh");
    expect(erase && program, "Flash command symbols");
    debug_boot();
    adv04_selector();
    struct GBASavedata* save = &((struct GBA*)core->board)->memory.savedata;
    struct ARMCore* cpu = core->cpu;
    expect(GBASavedataSize(save) == 131072, "Flash1M");
    static uint8_t guard[8192], before[131072], after[131072];
    uint8_t* aliases = save->data + 0xe000;
    aliases[4000] = aliases[8096] = 0x42;
    memcpy(guard, aliases, sizeof(guard));
    struct mCoreRewindContext rewind = {0};
    mCoreRewindContextInit(&rewind, 4, false);
    core->setKeys(core, KEY_A);
    frames(4);
    core->setKeys(core, 0);
    memcpy(before, save->data, sizeof(before));
    mCoreRewindAppend(&rewind, core);

    unsigned erases = 0, writes = 0;
    for (int i = 0; i < 50000000; ++i)
    {
        // Thumb PC points two halfwords ahead. r0 holds the full Flash address.
        unsigned pc = (unsigned)cpu->gprs[15] - 4;
        if (cpu->executionMode == MODE_THUMB && (pc == erase || pc == program))
        {
            unsigned address = cpu->gprs[0];
            expect(address < 131072, "Flash address in range");
            save->currentBank = save->data + ((address ^ 65536) & 65536);
            if (pc == erase)
                ++erases;
            else
            {
                ++writes;
                if (address >= 0x1e000 && (address & 4095) == 63)
                    break;
            }
        }
        core->step(core);
    }
    frames(120);
    expect(!memcmp(guard, aliases, sizeof(guard)), "bank 0 aliases survive global writes");
    expect(erases == 2 && writes > 2, "both auto and global writes exercised");
    expect(save->data[22] == 27 && save->data[63] == 0xa5, "auto committed in bank 0");
    expect(save->data[0x1e000 + 22] == 29 && save->data[0x1e000 + 63] == 0xa5, "global committed in bank 1");
    memcpy(after, save->data, sizeof(after));
    mCoreRewindAppend(&rewind, core);
    expect(mCoreRewindRestore(&rewind, core), "restore before both writes");
    expect(!memcmp(before, save->data, sizeof(before)), "rewind restores Flash");
    frames(660);
    expect(!memcmp(after, save->data, sizeof(after)), "replaying without injection produces identical Flash");
    mCoreRewindContextDeinit(&rewind);
    printf("PASS: %u erases and %u byte writes with opposite bank, rewind and replay\n", erases, writes);
}

int main(int argc, char** argv)
{
    expect(argc == 2, "Flash debug ROM");
    core = mCoreFind(argv[1]);
    expect(core && core->init(core), "initialize mGBA");
    mCoreInitConfig(core, NULL);
    mCoreConfigSetDefaultIntValue(&core->config, "skipBios", 1);
    mCoreConfigSetDefaultIntValue(&core->config, "logLevel", mLOG_FATAL | mLOG_ERROR);
    mCoreConfigSetDefaultIntValue(&core->config, "mute", 0);
    mCoreConfigSetDefaultIntValue(&core->config, "volume", 256);
    struct mStandardLogger logger;
    mStandardLoggerInit(&logger);
    mStandardLoggerConfig(&logger, &core->config);
    mLogSetDefaultLogger(&logger.d);
    mCoreLoadConfig(core);
    core->setVideoBuffer(core, pixels, 240);
    expect(mCoreLoadFile(core, argv[1]), "load ROM");
    exercise_flash();
    mCoreConfigDeinit(&core->config);
    core->deinit(core);
    mLogSetDefaultLogger(NULL);
    mStandardLoggerDeinit(&logger);
    return 0;
}
