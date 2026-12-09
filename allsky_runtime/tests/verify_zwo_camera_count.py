"""Run in the build stage, using the same object files as the shipping capture_ZWO."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

SDK_WRAPPERS = r"""
#include "ASICamera2.h"
#include <cstdio>
#include <cstdlib>

extern "C" int __wrap_ASIGetNumOfConnectedCameras() { return 2; }

extern "C" ASI_ERROR_CODE __wrap_ASIGetCameraProperty(ASI_CAMERA_INFO *info, int index) {
    if (index < 0 || index > 1) return ASI_ERROR_INVALID_INDEX;
    *info = {};
    std::snprintf(info->Name, sizeof(info->Name), "ZWO %s",
                  index ? "ASI290MM" : "ASI120MM Mini");
    info->CameraID = index;
    return ASI_SUCCESS;
}

extern "C" ASI_ERROR_CODE __wrap_ASIOpenCamera(int index) {
    std::printf("TEST_OPEN=%d\n", index);
    std::fflush(stdout);
    std::_Exit(0);
}
"""


def run_capture(binary, index, model):
    return subprocess.run(
        [binary, "-help", "-cameranumber", str(index), "-cameramodel", model],
        env={**os.environ, "ALLSKY_HOME": "/opt/runtime/allsky"},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15,
    )


def main():
    header = Path("include/allsky_common.h").read_text()
    inventory = Path(re.search(r'connectedCamerasFile\s*=\s*"([^"]+)"', header)[1])
    inventory.parent.mkdir(parents=True, exist_ok=True)
    models = ["ASI120MM Mini", "ASI290MM"]
    rows = [f"camera\tZWO\t{i}\t{model}\t0\t{model}\n" for i, model in enumerate(models)]
    symbols = ["ASIGetNumOfConnectedCameras", "ASIGetCameraProperty", "ASIOpenCamera"]
    libs = subprocess.check_output(["pkg-config", "--libs", "opencv4", "libusb-1.0"], text=True).split()
    with TemporaryDirectory() as scratch:
        wrappers = Path(scratch) / "sdk.cpp"
        binary = Path(scratch) / "capture_ZWO"
        wrappers.write_text(SDK_WRAPPERS)
        subprocess.run([
            "g++", "-std=c++11", "-Iinclude", str(wrappers), "capture_ZWO.o", "allsky_common.o",
            *(f"-Wl,--wrap={symbol}" for symbol in symbols),
            "lib/armv8/libASICamera2.a", *libs, "-pthread", "-o", str(binary),
        ], check=True)
        with inventory.open("x") as fixture:
            fixture.writelines(rows)
        try:
            for index, model in enumerate(models):
                result = run_capture(binary, index, model)
                if result.returncode or f"TEST_OPEN={index}" not in result.stdout.splitlines():
                    raise RuntimeError(f"Capture failed to select {model}: {result.stdout}")
            inventory.write_text(rows[0])
            result = run_capture(binary, 0, models[0])
            if not result.returncode or "driver found 2" not in result.stdout or "TEST_OPEN" in result.stdout:
                raise RuntimeError(f"Expected a stale inventory rejection: {result.stdout}")
        finally:
            inventory.unlink()


if __name__ == "__main__":
    main()
