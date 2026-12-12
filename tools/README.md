# Enable the Raspberry Pi HQ on Home Assistant OS

This optional helper is for a **Raspberry Pi 4 Model B running HAOS** with one official Raspberry Pi HQ camera (IMX477) on CSI. Use it only when the camera is absent from **Camera setup**. A working HQ needs no change, including after an app reinstall. USB ZWO cameras do not need this step.

The installer leaves the host boot partition alone. For a fresh card, a different board or a customised boot configuration, see the [offline method](../allsky_runtime/DOCS.md#raspberry-pi-hq-boot-setup). The helper requires the standard Pi 4 HAOS layout and deliberately stops on unexpected settings.

## Before you start

- Connect or reseat the CSI ribbon only with the host shut down and power disconnected. Use the camera connector.
- Back up Home Assistant, keep a separate copy of the boot configuration if possible and plan for a full host restart. Home Assistant and its automations will be offline during the reboot.
- Use the **[Advanced SSH & Web Terminal](https://github.com/hassio-addons/app-ssh)** community app with existing local Docker access. The standard **Terminal & SSH** app is insufficient for this method. If Docker access is unavailable, use the offline method. Leave **Allsky for HA** in Protection Mode.
- Stop Allsky and any other camera service before applying a change. Avoid host updates while editing the boot partition.

## 1. Download, verify and inspect

In **Advanced SSH & Web Terminal**, run the following. These commands save the [script](haos-imx477.sh) in the terminal's temporary directory. They leave the boot partition untouched.

```sh
cd /tmp
curl -fsSL https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/main/tools/haos-imx477.sh -o haos-imx477.sh
echo 'e5f3e08d2ebcfcaa9899e3b8bf84ac6417ebd275dcd8ce198f0003f498ae4600  haos-imx477.sh' | sha256sum -c -
cat haos-imx477.sh
```

Continue only if the checksum reports **OK** and you have reviewed the script. It uses the installed terminal image, without network access or image downloads. The helper container gets the board model read-only and the HAOS boot partition at `/bootcfg`. It has no Docker socket or privileged mode.

## 2. Check without writing

```sh
sh /tmp/haos-imx477.sh --check
```

The check mounts the boot partition read-only. It verifies the board, the presence of `overlays/imx477.dtbo` and the layout of `/mnt/boot/config.txt` on the host. Review the proposed changes under the final `[all]` section.

```ini
camera_auto_detect=0
dtoverlay=imx477
```

An existing `camera_auto_detect=0` is kept. If the HQ overlay is present, stop here. If automatic detection is enabled, there is a custom overlay or the script reports an unexpected layout, use the [manual instructions](../allsky_runtime/DOCS.md#raspberry-pi-hq-boot-setup). Do not combine `camera_auto_detect=1` with the manual overlay.

## 3. Apply and verify

Proceed only if the check shows the expected change. This command requests write access to **hassos-boot**, creates and verifies `config.txt.backup-before-imx477` there and checks the updated file. It refuses to overwrite a different backup.

```sh
sh /tmp/haos-imx477.sh --apply
```

Wait for **Verified config.txt**. If the command fails, inspect the error before restarting. Running the check again should report that the overlay is configured.

## 4. Reboot the host and confirm capture

Only when it is safe to interrupt Home Assistant, run this separate command.

```sh
ha host reboot
```

Once Home Assistant is back, start **Allsky for HA**. Open **Camera setup**, select the HQ and wait for a new frame in Control Deck. If the camera is listed but the startup image remains, check the [capture log and exposure](../allsky_runtime/DOCS.md#checking-the-first-frame).

## Undo the change

Repeat the download and verification if the terminal restarted. Run the following to restore the saved file. The command refuses to overwrite later edits and leaves the backup in place.

```sh
sh /tmp/haos-imx477.sh --restore
```

After a verified restore, reboot the host again. If HAOS cannot boot, power down, attach the boot drive to another computer and copy `config.txt.backup-before-imx477` over `config.txt` on **hassos-boot**. Use your own saved copy if necessary.

## Validation and references

The offline tests exercise file changes in temporary directories and simulate Docker arguments. The helper was also checked against a copy of the [HAOS 18.5 Pi 4 configuration](https://github.com/home-assistant/operating-system/blob/18.5/buildroot-external/board/raspberrypi/config.txt). The downloadable helper still needs validation on a physical host. It is separate from the Allsky image.

- [HAOS boot mount](https://github.com/home-assistant/operating-system/blob/18.5/buildroot-external/rootfs-overlay/usr/lib/systemd/system/mnt-boot.mount)
- [Raspberry Pi camera configuration](https://www.raspberrypi.com/documentation/accessories/camera-software.html)
- [Raspberry Pi firmware settings](https://www.raspberrypi.com/documentation/computers/config_txt.html)
