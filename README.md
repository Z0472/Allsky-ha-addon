# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. The project aims to preserve upstream Allsky functionality while adapting the container lifecycle and security boundary for HAOS.

## Release status

The first ARM64 test release is being prepared. No installable app or container image is advertised yet. Please do not add this repository to Home Assistant until the installation instructions and a versioned release are available.

Planned installation: a prebuilt container image downloaded by Home Assistant Supervisor, with Protection Mode enabled. USB ZWO acquisition has been tested on a dedicated HAOS lab; Raspberry Pi CSI camera support and full upstream administration and analytics are still under development. The public test distribution will document its limitations.

Allsky was originally created by Thomas Jacquin and is maintained by the Allsky Team. This independent integration is not endorsed by Allsky Team or Home Assistant. Upstream and third-party licenses apply.
