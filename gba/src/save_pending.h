#ifndef MANOSABA_SAVE_PENDING_H
#define MANOSABA_SAVE_PENDING_H
#include <cstdint>
namespace manosaba
{
// Only the newest revision matters. The shared I/O buffer owns an immutable
// copy while a request is in flight.
struct save_pending
{
    unsigned revision = 0, exhausted_at = 0;
    uint16_t delay = 0;
    uint8_t failures = 0;
    bool dirty = false, invalid = false, unconfirmed = false;
    void change()
    {
        ++revision;
        dirty = true;
        invalid = false;
    }
    void discard()
    {
        change();
        dirty = unconfirmed = false;
        failures = delay = 0;
    }
    bool ready() const
    {
        return dirty && !delay && !invalid && (failures < 3 || exhausted_at != revision);
    }
    void finish(unsigned written, bool success, bool bad_state = false)
    {
        if (!dirty)
            return;
        if (success)
        {
            failures = delay = 0;
            if (written == revision)
                dirty = unconfirmed = false;
        }
        else
        {
            unconfirmed = true;
            if (bad_state)
            {
                invalid = written == revision;
                return;
            }
            if (failures < 3)
                ++failures;
            delay = failures < 3 ? uint16_t(failures * 180) : 900;
            exhausted_at = written;
        }
    }
};
} // namespace manosaba
#endif
