"""Exercise the original Allsky header against the deployed local zone and a fixed clock."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile


# The original sunwait and PHP read the wall clock independently. Only freeze
# wall time for these child processes; timeouts continue to use monotonic time.
CLOCK_SOURCE = """
#define _GNU_SOURCE
#include <stdlib.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
time_t time(time_t *out) {
    time_t fixed = (time_t)atoll(getenv("ALLSKY_TEST_EPOCH"));
    if (out) *out = fixed;
    return fixed;
}
int gettimeofday(struct timeval *out, void *zone) {
    (void)zone;
    out->tv_sec = time(NULL);
    out->tv_usec = 0;
    return 0;
}
int clock_gettime(clockid_t clock, struct timespec *out) {
    if (clock != CLOCK_REALTIME) return syscall(SYS_clock_gettime, clock, out);
    out->tv_sec = time(NULL);
    out->tv_nsec = 0;
    return 0;
}
"""

PHP_PROBE = """
require '/opt/upstream/html/includes/functions.php';
$settings_array = ['latitude' => '+50.0', 'longitude' => '+15.0', 'angle' => -6];
$status = getDayNightStatus();
$status['localClock'] = (new DateTimeImmutable())->format('Y-m-d H:i P');
echo json_encode($status, JSON_THROW_ON_ERROR);
"""


def main():
    assert Path("/etc/timezone").read_text().strip() == "Europe/Prague"
    assert Path("/etc/localtime").samefile("/usr/share/zoneinfo/Europe/Prague")
    expectations = [
        # Fixed date, correct local clock, phase, civil dawn, sunrise, midday,
        # sunset, civil dusk, next event, time until next event.
        ("2026-12-08T11:00:00+00:00", "2026-12-08 12:00 +01:00", "day",
         "07:05", "07:41", "11:50", "16:00", "16:36", "16:36", "4h 36m"),
        ("2026-12-08T22:55:00+00:00", "2026-12-08 23:55 +01:00", "night",
         "07:05", "07:41", "11:50", "16:00", "16:36", "07:05", "7h 10m"),
        ("2026-12-08T23:05:00+00:00", "2026-12-09 00:05 +01:00", "night",
         "07:06", "07:42", "11:51", "16:00", "16:36", "07:06", "7h 1m"),
        ("2026-07-01T10:00:00+00:00", "2026-07-01 12:00 +02:00", "day",
         "04:09", "04:52", "13:03", "21:15", "21:57", "21:57", "9h 57m"),
    ]
    fields = ["localClock", "state", "dawn", "sunrise", "midday", "sunset", "dusk",
              "nextTransitionTime", "transitionDuration"]
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "clock.c"
        library = Path(temp) / "clock.so"
        source.write_text(CLOCK_SOURCE)
        subprocess.run(["cc", "-shared", "-fPIC", str(source), "-o", str(library)], check=True)
        for instant, *expected in expectations:
            # OS localtime is also correct in a clean worker environment.
            env = {
                "PATH": "/opt/ha-web/native-bin:/usr/local/bin:/usr/bin:/bin",
                "ALLSKY_HOME": "/opt/runtime/allsky",
                "ALLSKY_TEST_EPOCH": str(int(datetime.fromisoformat(instant).timestamp())),
                "LD_PRELOAD": str(library),
            }
            result = subprocess.check_output(["php", "-r", PHP_PROBE], env=env, text=True)
            status = json.loads(result)
            actual = [status[field] for field in fields]
            assert actual == expected, (instant, actual, expected)
    print("Original native solar header: local CET/CEST events, next event and countdown across midnight verified")


if __name__ == "__main__":
    main()
