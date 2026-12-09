# Third-party information

Allsky: [upstream pinned source](https://github.com/AllskyTeam/allsky/tree/a3d160569849a883be8edce4c8e0106bd5e4197d), MIT.

Allsky Modules: [pinned source](https://github.com/AllskyTeam/allsky-modules/tree/f4630db572c3e9e0edde3ed2365d5115ad14ac1c), MIT.

ZWO SDK: [upstream license](https://github.com/AllskyTeam/allsky/blob/a3d160569849a883be8edce4c8e0106bd5e4197d/server/assets/asi_sdk/license.txt), MIT-style terms. Notices retained in image.

Liberation fonts, Debian packages, Python and JavaScript dependencies have their respective licenses. The integration's MIT license does not supersede these.

## CSI additions for 0.0.38

The CSI runtime adds the following components to the existing 0.0.37 distribution. Package copyright files remain in the image under `/usr/share/doc/<package>/copyright`; the complete per-file terms in those files take precedence over this summary.

| Component | Pinned version | Notice and source |
| --- | --- | --- |
| Original Allsky `capture_RPi` | `a3d160569849a883be8edce4c8e0106bd5e4197d` | MIT; `/opt/upstream/LICENSE`; [original source](https://github.com/AllskyTeam/allsky/tree/a3d160569849a883be8edce4c8e0106bd5e4197d), [download source archive](https://github.com/AllskyTeam/allsky/archive/a3d160569849a883be8edce4c8e0106bd5e4197d.tar.gz) |
| `rpicam-apps-core`, `librpicam-app1` | `1.9.0-1~bpo12+1` | BSD-2-Clause; [upstream license and source](https://github.com/raspberrypi/rpicam-apps/tree/eca9928b76c106141667288f1cef935d02ba59b3), [download source archive](https://github.com/raspberrypi/rpicam-apps/archive/eca9928b76c106141667288f1cef935d02ba59b3.tar.gz); [Raspberry Pi package/source archive](https://archive.raspberrypi.com/debian/pool/main/r/rpicam-apps/) |
| `libcamera0.5`, `libcamera-ipa` | `0.5.2+rpt20250903-1~bpo12+1` | Core LGPL-2.1-or-later; Raspberry Pi IPA/pipeline source BSD-2-Clause, with other per-file terms retained. [exact package source including Debian build files](https://github.com/RPi-Distro/libcamera/tree/c12864890ddd47b5965a03bb5c190bc4bc504a9b), [download exact package source archive](https://github.com/RPi-Distro/libcamera/archive/c12864890ddd47b5965a03bb5c190bc4bc504a9b.tar.gz); [package copyright](https://github.com/RPi-Distro/libcamera/blob/c12864890ddd47b5965a03bb5c190bc4bc504a9b/debian/copyright); [Raspberry Pi source archive](https://archive.raspberrypi.com/debian/pool/main/libc/libcamera/) |
| `libpisp1`, `libpisp-common` | `1.2.1-1` | BSD-2-Clause; [upstream license and source](https://github.com/raspberrypi/libpisp/tree/981977ff21f32c8a97d2a0ecbdff3e39d42ccce3), [download source archive](https://github.com/raspberrypi/libpisp/archive/981977ff21f32c8a97d2a0ecbdff3e39d42ccce3.tar.gz); [Raspberry Pi package/source archive](https://archive.raspberrypi.com/debian/pool/main/libp/libpisp/) |

The libcamera package source is the Raspberry Pi packaging release `pios/0.5.2+rpt20250903-1_bpo12+1`; its Debian changelog identifies the exact installed version. Plain upstream libcamera 0.5.2 or a Debian-only snapshot lookup does not identify this Raspberry Pi package revision.

These links identify the listed source revisions. They do not record a completed 0.0.38 image inventory or publication; those results belong to the exact release image's separate evidence.

## Historical distribution-preparation note

The following earlier review note is retained as historical evidence. It does not record an inventory or publication decision for the 0.0.38 image:

> The test image retains its license notices. Corresponding source availability for applicable copyleft components and the original Moon Phases font redistribution conditions remain to be verified before public binary redistribution. This file is not a declaration of full clearance.

No private development history or runtime data is published in this repository.
