"""Compare native WebUI sunwait calls with the pinned executable at fixed instants."""
import os
from pathlib import Path
import subprocess
import tempfile


def check_native_sunwait(wrapper, original):
    with tempfile.TemporaryDirectory() as tmp:
        # The upstream poll command reads the system clock; hold it fixed so this
        # regression can run on any date without depending on the runner's sunset.
        clock = Path(tmp, "clock.c")
        clock.write_text("""
#include <stdlib.h>
#include <time.h>
time_t time(time_t *out) {
    time_t fixed = (time_t)atoll(getenv("SUNWAIT_TEST_EPOCH"));
    if (out) *out = fixed;
    return fixed;
}
""")
        lib = Path(tmp, "clock.so")
        subprocess.run(["cc", "-shared", "-fPIC", str(clock), "-o", str(lib)], check=True)

        def read(binary, args):
            result = subprocess.run([str(binary), *args], env=env, capture_output=True, timeout=4)
            return result.returncode, result.stdout, result.stderr

        poll = ["poll", "exit", "set", "angle", "-6"]
        calls = [
            poll, ["list", "angle", "-6"], ["list", "rise", "angle", "-6"],
            ["list", "set", "angle", "-6"], ["list", "rise", "civil"],
            ["list", "set", "civil"], ["list", "rise", "daylight"], ["list", "set", "daylight"],
        ]
        for zone in ("UTC", "Europe/Prague"):
            for epoch, phase in [(1796727600, 2), (1796688000, 3)]:  # Dec 8, 2026 at 11:00 / 00:00 UTC
                env = dict(os.environ, TZ=zone, LD_PRELOAD=str(lib), SUNWAIT_TEST_EPOCH=str(epoch))
                assert read(original, [*poll, "50N", "15E"])[0] == phase
                for call in calls:
                    for pair, bearings in [
                        (["+50.0", "+15.0"], ["50.0N", "15.0E"]),
                        (["50.0", "15.0"], ["50.0N", "15.0E"]),
                        (["-33.8", "-70.5"], ["33.8S", "70.5W"]),
                        (["50,5", "15.0e"], ["50.5N", "15.0e"]),
                    ]:
                        assert read(wrapper, call + pair) == read(original, call + bearings), (call, pair)
        unchanged = [
            ["list", "angle", "-6", "50n", "15e"],
            ["poll", "exit", "angle", "-6", "50N", "15E"],  # native capture
            ["list", "1", "angle", "-6", "+50.0", "+15.0"],
            ["list", "angle", "-6", "+50.0", "+15.0", "d", "8"],
            ["report", "52N", "10E"], ["unknown", "extra value"],
            ["list", "angle", "-6", "+90.1", "+15.0"],
            ["list", "angle", "-6", "50S", "-180.01"],
            ["list", "angle", "-6", "15E", "+5"],
            ["list", "angle", "invalid", "+50", "+15"],
        ]
        for args in unchanged:
            assert read(wrapper, args) == read(original, args), ("passthrough", args)
    print("Native WebUI sunwait coordinates, day/night, solar times and argument passthrough verified")


if __name__ == "__main__":
    check_native_sunwait("/opt/ha-web/native-bin/sunwait", "/opt/upstream/bin/sunwait")
