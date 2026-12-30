/* A clock that moves by TICK microseconds each time it is read. Preloaded into both programs, it makes
   their time limits strike at the same reading, however fast the machine or the program is.
   Built by parity.py: cc -shared -fPIC -O2 ticking_clock.c -o ticking_clock.so */
#include <stdlib.h>
#include <time.h>

int clock_gettime(clockid_t clock, struct timespec *t)
{
    static long reads, tick = -1;
    if (tick < 0)
        tick = getenv("TICK") ? atol(getenv("TICK")) : 0;
    long us = ++reads * tick;
    t->tv_sec = 1000 + us / 1000000;
    t->tv_nsec = us % 1000000 * 1000;
    return 0;
}
