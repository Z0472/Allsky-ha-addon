#include <iostream>
#include <string>
#include "ASICamera2.h"

// Output exactly the upstream connected_cameras.txt TSV format.
// No open/init/exposure calls.
int main() {
    int count = ASIGetNumOfConnectedCameras();
    if (count < 0 || count > 10) return 1;
    for (int i = 0; i < count; ++i) {
        ASI_CAMERA_INFO info{};
        if (ASIGetCameraProperty(&info, i) != ASI_SUCCESS) return 2;
        std::string name(info.Name);
        if (name.rfind("ZWO ", 0) == 0) name.erase(0, 4);
        if (name.empty() || name.find_first_of("\t\r\n") != std::string::npos) return 3;
        std::cout << "camera\tZWO\t" << i << "\t" << name << "\t0\t" << name << "\n";
    }
    return 0;
}
