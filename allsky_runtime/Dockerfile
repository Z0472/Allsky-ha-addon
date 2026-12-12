FROM debian:bookworm-slim AS build
ARG UPSTREAM_REF=a3d160569849a883be8edce4c8e0106bd5e4197d
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git make g++ pkg-config jq python3 php-cli libopencv-dev libusb-1.0-0-dev fonts-liberation2 && rm -rf /var/lib/apt/lists/*
RUN git init /opt/upstream && cd /opt/upstream && git remote add origin https://github.com/AllskyTeam/allsky.git && git fetch --depth 1 origin "$UPSTREAM_REF" && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = "$UPSTREAM_REF"
ARG MODULES_REF=f4630db572c3e9e0edde3ed2365d5115ad14ac1c
RUN git init /opt/module-source && cd /opt/module-source && git remote add origin https://github.com/AllskyTeam/allsky-modules.git && git fetch --depth 1 origin "$MODULES_REF" && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = "$MODULES_REF" && echo '823a70346696ed95cc33cfcee0a3f4cb141b8204b00e591b3c65dfe486ab5db0  allsky_publishdata/allsky_publishdata.py' | sha256sum -c -
WORKDIR /opt/upstream/src
COPY zwo-camera-count.patch /tmp/zwo-camera-count.patch
RUN git -C /opt/upstream apply /tmp/zwo-camera-count.patch
# Generate real paths and exit codes using the original helper.
RUN mkdir -p /opt/runtime && ln -s /opt/upstream /opt/runtime/allsky && /bin/bash -c 'export ALLSKY_HOME=/opt/runtime/allsky; source "$ALLSKY_HOME/variables.sh" --force; source "$ALLSKY_HOME/scripts/installUpgradeFunctions.sh"; update_allsky_common ""' && ! grep -q 'XX_.*_XX' include/allsky_common.h && make -j2 capture_ZWO capture_RPi keogram startrails && make sunwait
COPY tests/verify_zwo_camera_count.py /tmp/verify_zwo_camera_count.py
RUN python3 /tmp/verify_zwo_camera_count.py
COPY inventory.cpp /tmp/inventory.cpp
RUN g++ -O2 -Wall -Wextra -Iinclude /tmp/inventory.cpp lib/armv8/libASICamera2.a -lusb-1.0 -lpthread -o /tmp/zwo-inventory
RUN mkdir -p /out/bin && cp capture_ZWO capture_RPi keogram startrails sunwait /out/bin/ && ldd /out/bin/* > /out/linked-libraries && ! grep -q 'not found' /out/linked-libraries
# Render the original editor without the upstream administrative bootstrap.
COPY editor_build/ /tmp/editor-build/
# Substitute known upstream Microsoft fonts before any final-image COPY.
RUN python3 /tmp/editor-build/font_policy.py /opt/upstream/config_repo/overlay/system_fonts /usr/share/fonts/truetype/liberation2 /tmp/editor-build/font-originals.json /out/font-policy.json && cp /usr/share/doc/fonts-liberation2/copyright /out/LIBERATION-LICENSE.txt
RUN ALLSKY_UPSTREAM=/opt/upstream php /tmp/editor-build/render_original.php > /tmp/editor-manifest.json && python3 /tmp/editor-build/package_editor_assets.py /opt/upstream /tmp/editor-manifest.json /out/editor > /out/editor-index.json && ALLSKY_UPSTREAM=/opt/upstream php /tmp/editor-build/render_original.php --preview-html > /out/editor/overlay_preview.html && mkdir -p /out/editor/overlay/system_fonts && test -f /opt/upstream/config_repo/overlay/system_fonts/Arial.ttf && test ! -L /opt/upstream/config_repo/overlay/system_fonts/Arial.ttf && cp /opt/upstream/config_repo/overlay/system_fonts/Arial.ttf /out/editor/overlay/system_fonts/Arial.ttf
# Retain original Highcharts assets for the native Chart Manager.
RUN test -f /opt/upstream/html/js/highcharts/code/highcharts.js
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends bash ca-certificates tzdata jq python3 python3-venv python3-dev build-essential swig libgfortran5 libopenblas0-pthread libgpiod2 ffmpeg imagemagick sqlite3 bc lftp gawk procps usbutils curl wget dialog ncurses-bin rsync openssh-client zip unzip util-linux lighttpd php8.2-fpm php8.2-cli php8.2-gd php8.2-sqlite3 php8.2-curl php8.2-zip tini gosu libopencv-dev libusb-1.0-0 libcap2-bin && rm -rf /var/lib/apt/lists/*
# This is the official key update referenced by raspberrypi/rpi-image-gen#171.
# Pin both its source commit and the exact Git blob. Never disable apt signature checks.
ARG RPI_KEY_REF=1f5851b24a6ac25b91edfaed5f2b59e770d0ac9e
ARG RPI_KEY_BLOB=e0ada06a3ab4633137053188d6cc1f77b77237a8
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git gawk jq binutils && rm -rf /var/lib/apt/lists/*
RUN test "$(dpkg --print-architecture)" = arm64 && \
    install -d -m 0755 /etc/apt/keyrings && \
    curl --proto '=https' --tlsv1.2 -fsSL "https://raw.githubusercontent.com/raspberrypi/rpi-image-gen/$RPI_KEY_REF/keydir/raspberrypi-archive-keyring.gpg" -o /etc/apt/keyrings/raspberrypi.gpg && \
    test "$(git hash-object /etc/apt/keyrings/raspberrypi.gpg)" = "$RPI_KEY_BLOB" && \
    chmod 0644 /etc/apt/keyrings/raspberrypi.gpg && \
    printf '%s\n' 'deb [arch=arm64 signed-by=/etc/apt/keyrings/raspberrypi.gpg] https://archive.raspberrypi.com/debian bookworm main' > /etc/apt/sources.list.d/rpi-camera.list && \
    printf '%s\n' 'Package: rpicam-apps* librpicam-app* libcamera* libpisp*' 'Pin: origin archive.raspberrypi.com' 'Pin-Priority: 700' '' 'Package: *' 'Pin: origin archive.raspberrypi.com' 'Pin-Priority: -1' > /etc/apt/preferences.d/rpi-camera
# Use the Pi-maintained libcamera/IPA with its matching packaged rpicam CLI.
# Preserve the exact camera package versions that passed userspace gate 2.
# This is an experimental camera-stack lock, not a complete production OS lock.
RUN apt-get update -o APT::Update::Error-Mode=any && \
    apt-cache policy rpicam-apps-core libcamera-ipa && \
    apt-get install -y --no-install-recommends \
        rpicam-apps-core=1.9.0-1~bpo12+1 librpicam-app1=1.9.0-1~bpo12+1 \
        libcamera0.5=0.5.2+rpt20250903-1~bpo12+1 libcamera-ipa=0.5.2+rpt20250903-1~bpo12+1 \
        libpisp1=1.2.1-1 libpisp-common=1.2.1-1 && \
    install -d /opt/csi-evidence && \
    dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /opt/csi-evidence/packages.tsv && \
    rm -rf /var/lib/apt/lists/*
# HAOS DMA heaps are root:root 0600. Grant DAC_OVERRIDE to the external
# rpicam executable only. Native Allsky capture, worker and WebUI stay nonroot.
RUN test -x /usr/bin/rpicam-still && \
    setcap cap_dac_override=ep "$(readlink -f /usr/bin/rpicam-still)" && \
    getcap -n "$(readlink -f /usr/bin/rpicam-still)" | grep -q cap_dac_override
COPY --from=build /out/bin /opt/upstream/bin
COPY --from=build /tmp/zwo-inventory /opt/upstream/bin/zwo-inventory
COPY --from=build /opt/upstream/variables.sh /opt/upstream/version /opt/upstream/LICENSE /opt/upstream/
COPY --from=build /opt/upstream/scripts /opt/upstream/scripts
COPY --from=build /opt/upstream/allsky.sh /opt/upstream/remoteWebsiteInstall.sh /opt/upstream/
COPY --from=build /opt/upstream/notificationImages /opt/upstream/notificationImages
COPY --from=build /opt/upstream/config_repo /opt/upstream/config_repo
# The pinned notification script asks ImageMagick for Helvetica-Bold.
# Use the immutable Liberation Sans Bold already installed by font_policy.
RUN test -s /opt/upstream/config_repo/overlay/system_fonts/Arial_Bold.ttf && \
    sed -i '/<\/typemap>/i\  <type name="Helvetica-Bold" family="Helvetica" weight="700" style="normal" glyphs="/opt/upstream/config_repo/overlay/system_fonts/Arial_Bold.ttf"/>' /etc/ImageMagick-6/type.xml && \
    convert -size 320x140 xc:black -font Helvetica-Bold -pointsize 24 -fill yellow -gravity center -annotate 0 WARNING null:
COPY --from=build /opt/upstream/html /opt/upstream/html
COPY --from=build /opt/module-source/allsky_publishdata/allsky_publishdata.py /opt/allsky/modules/allsky_publishdata.py
COPY --from=build /opt/module-source/allsky_publishdata/requirements.txt /opt/ha-web/publishdata-requirements.txt
COPY --from=build /opt/module-source/LICENSE /opt/allsky/MODULES-LICENSE
COPY --from=build /opt/upstream/server/assets/asi_sdk/license.txt /opt/upstream/ASI-SDK-LICENSE.txt
COPY patch-runtime.py /opt/ha-web/patch-runtime.py
RUN python3 /opt/ha-web/patch-runtime.py && bash -n /opt/upstream/allsky.sh && bash -n /opt/upstream/scripts/functions.sh
RUN python3 -m venv /opt/upstream/venv && /opt/upstream/venv/bin/pip install --no-cache-dir -r /opt/upstream/config_repo/requirements-bookworm-64.txt pyserial smbus2 -r /opt/ha-web/publishdata-requirements.txt && /opt/upstream/venv/bin/pip check
RUN ln -s /opt/upstream/bin/sunwait /usr/local/bin/sunwait
COPY native-sunwait /opt/ha-web/native-bin/sunwait
COPY csi-bin/timeout /opt/ha-web/csi-bin/timeout
RUN chmod 755 /opt/ha-web/csi-bin/timeout && bash -n /opt/ha-web/csi-bin/timeout
RUN groupadd --system allsky && useradd --system --gid allsky --create-home allsky && mkdir -p /opt/runtime/allsky /opt/ha-web /run/ha-allsky /var/log && touch /var/log/allsky.log /var/log/allskyperiodic.log && chown allsky:allsky /var/log/allsky.log /var/log/allskyperiodic.log && chown allsky:allsky /opt/runtime/allsky /run/ha-allsky && ldd /opt/upstream/bin/* > /tmp/linked-libraries && ! grep -q 'not found' /tmp/linked-libraries
COPY bootstrap.sh start.sh NativeOverlaySelectionStage.php NativeOverlayReader.php NativeOverlayDrafts.php editor_drafts.php /opt/ha-web/
COPY lighttpd.conf php-fpm.conf native-prepend.php /opt/ha-web/
COPY setup.php setup_api.php setup.js camera_switch.php health.php index.php live.php native_settings.php dashboard.php telemetry.php dashboard.js dashboard.css settings_api.php settings_editor.js sky.php archive.php archive_media.php archive_catalog.php modules.php modules_api.php modules_editor.js overlay_selection_api.php overlay_selection.html overlay_selection.js overlay_read_api.php /opt/ha-web/public/
RUN mkdir -p /opt/ha-web/public/js/jquery/dist /opt/ha-web/public/css && cp /opt/upstream/html/js/jquery/dist/jquery.min.js /opt/ha-web/public/js/jquery/dist/ && cp /opt/upstream/html/css/allsky.css /opt/ha-web/public/css/ && cp /opt/upstream/html/js/bootstrap/dist/css/bootstrap.min.css /opt/ha-web/public/css/bootstrap.min.css
COPY --from=build /out/editor/ /opt/ha-web/public/
COPY --from=build /out/editor-index.json /opt/ha-web/editor-index.json
COPY --from=build /out/font-policy.json /out/LIBERATION-LICENSE.txt /opt/ha-web/
COPY LICENSE /opt/ha-web/HA-ALLSKY-LICENSE.txt
COPY editor_routes/ /opt/ha-web/public/includes/
COPY ha-overlay-preview.js /opt/ha-web/public/
COPY camera_inventory.py first_camera_transaction.py dashboard_snapshot.py native_camera.py native_service.py first_start.py provision.py activation.py supervisor.py launcher.py presentation.py settings_stage.py overlay_selection.py configuration_start.py resource_guard.py mqtt_config.py module_flow.py stage_plan.py apply_stage.py modules_start.py /opt/ha-web/
COPY tests/ /opt/ha-web/tests/
RUN ln -sfn /opt/upstream/html/includes/functions.php /opt/upstream/scripts/functions.php && chmod 755 /opt/ha-web/bootstrap.sh /opt/ha-web/start.sh
EXPOSE 8099 8100
ENTRYPOINT ["/usr/bin/tini","-g","--","/bin/bash","/opt/ha-web/start.sh"]
