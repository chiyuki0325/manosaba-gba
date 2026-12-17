#include "flash_driver.h"
namespace manosaba::flash_driver
{
namespace
{
volatile uint8_t* const memory = reinterpret_cast<volatile uint8_t*>(0x0e000000);
volatile uint16_t* const ime = reinterpret_cast<volatile uint16_t*>(0x04000208);
__attribute__((section(".ewram_bss"))) unsigned pending_address;
__attribute__((section(".ewram_bss"))) uint8_t pending_value;
void unlock()
{
    memory[0x5555] = 0xaa;
    memory[0x2aaa] = 0x55;
}
// A rewind may restore EWRAM independently of the cartridge window.
// Select inside the same interrupt-free sequence as each destructive command.
void select(unsigned address)
{
    unlock();
    memory[0x5555] = 0xb0;
    memory[0] = uint8_t(address >> 16);
}
} // namespace
__attribute__((section(".ewram"), noinline)) bool detect()
{
    *reinterpret_cast<volatile uint16_t*>(0x04000204) |= 3;
    uint16_t enabled = *ime;
    *ime = 0;
    // Exercise the 1M bank command before ID; auto-detecting emulators start at 512K.
    select(0x10000);
    unlock();
    memory[0x5555] = 0x90;
    unsigned id = unsigned(memory[0]) | (unsigned(memory[1]) << 8);
    unlock();
    memory[0x5555] = 0xf0;
    *ime = enabled;
    return id == 0x09c2 || id == 0x1362;
}
__attribute__((section(".ewram"), noinline)) void read(unsigned address, void* destination, unsigned length)
{
    auto* out = static_cast<uint8_t*>(destination);
    while (length)
    {
        uint16_t enabled = *ime;
        *ime = 0;
        select(address);
        *ime = enabled;
        unsigned offset = address & 65535;
        unsigned count = 65536 - offset;
        if (count > length)
            count = length;
        for (unsigned i = 0; i < count; ++i)
            *out++ = memory[offset + i];
        address += count;
        length -= count;
    }
}
void erase(unsigned address)
{
    uint16_t enabled = *ime;
    *ime = 0;
    select(address);
    unlock();
    memory[0x5555] = 0x80;
    unlock();
    memory[address & 65535] = 0x30;
    *ime = enabled;
    pending_address = address;
    pending_value = 255;
}
void program(unsigned address, uint8_t value)
{
    uint16_t enabled = *ime;
    *ime = 0;
    select(address);
    unlock();
    memory[0x5555] = 0xa0;
    memory[address & 65535] = value;
    *ime = enabled;
    pending_address = address;
    pending_value = value;
}
__attribute__((section(".ewram"), noinline)) bool ready()
{
    // No new command while the chip is busy.
    return memory[pending_address & 65535] == pending_value;
}
} // namespace manosaba::flash_driver
