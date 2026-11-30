# Vendor init and hardware-path inventory

## Result

- Parsed vendor init files: **96**.
- Declared services: **211**.
- Services executing from `/vendor/bin/hw`: **54**.
- Vendor init services executing `/system/*`: **35**.
- Services using the legacy `/system/vendor` alias (still vendor-owned): **32**.
- HCT/MTC-named services: **11**.
- Referenced `/dev` paths: **78**.
- World-writable `0666`/`0777` rules: **34**.

## Hardware HAL services

| Service | Executable | User | Groups |
|---|---|---|---|
| `vendor.atrace-hal-1-0` | `/vendor/bin/hw/android.hardware.atrace@1.0-service` | system | system |
| `vendor.audio-hal` | `/vendor/bin/hw/android.hardware.audio.service` | audioserver | audio camera drmrpc inet media mediadrm net_bt net_bt_admin net_bw_acct wakelock context_hub |
| `vendor.bluetooth-1-0-qti` | `/vendor/bin/hw/android.hardware.bluetooth@1.0-service-qti` | bluetooth | bluetooth system wakelock oem_2901 net_raw |
| `vendor.boot-hal-1-1` | `/vendor/bin/hw/android.hardware.boot@1.1-service` | root | root |
| `vendor.camera-provider-2-4` | `/vendor/bin/hw/android.hardware.camera.provider@2.4-service` | cameraserver | audio camera input drmrpc |
| `vendor.cas-hal-1-2` | `/vendor/bin/hw/android.hardware.cas@1.2-service` | media | mediadrm drmrpc |
| `vendor.drm-clearkey-hal-1-3` | `/vendor/bin/hw/android.hardware.drm@1.3-service.clearkey` | media | media mediadrm |
| `vendor.drm-widevine-hal-1-3` | `/vendor/bin/hw/android.hardware.drm@1.3-service.widevine` | media | media mediadrm drmrpc system |
| `gatekeeper-1-0` | `/vendor/bin/hw/android.hardware.gatekeeper@1.0-service-qti` | system | system |
| `vendor.gnss_service` | `/vendor/bin/hw/android.hardware.gnss@1.0-service` | gps | system gps radio |
| `gnss_service` | `/vendor/bin/hw/android.hardware.gnss@2.1-service-qti` | gps | system gps radio vendor_qti_diag |
| `vendor.hwcomposer-2-4` | `/vendor/bin/hw/android.hardware.graphics.composer@2.4-service` | system | graphics drmrpc |
| `health-hal-2-1` | `/vendor/bin/hw/android.hardware.health@2.1-service` | system | system |
| `vendor.keymaster-4-1` | `/vendor/bin/hw/android.hardware.keymaster@4.1-service-qti` | system | system drmrpc |
| `vendor.light-qti` | `/vendor/bin/hw/android.hardware.lights-service.qti` | system | system |
| `vendor.media.omx` | `/vendor/bin/hw/android.hardware.media.omx@1.0-service` | mediacodec | camera drmrpc mediadrm audio |
| `vendor.memtrack-hal-1-0` | `/vendor/bin/hw/android.hardware.memtrack@1.0-service` | system | system |
| `mtc_mfi_service` | `/vendor/bin/hw/android.hardware.mtc.mfi@1.0-service` | system | system usb |
| `neuralnetworks_hal_service` | `/vendor/bin/hw/android.hardware.neuralnetworks@1.3-service-qti` | system | system |
| `vendor.power` | `/vendor/bin/hw/android.hardware.power-service` | system | system |
| `vendor.sensors-hal-2-0-multihal` | `/vendor/bin/hw/android.hardware.sensors@2.0-service.multihal` | system | system wakelock context_hub |
| `vendor.usb-hal-1-0` | `/vendor/bin/hw/android.hardware.usb@1.0-service` | system | system |
| `wpa_supplicant` | `/vendor/bin/hw/wpa_supplicant` | default |  |
| `vendor.wifi_hal_legacy` | `/vendor/bin/hw/android.hardware.wifi@1.0-service` | wifi | wifi gps |
| `hostapd` | `/vendor/bin/hw/hostapd` | wifi | wifi net_raw net_admin |
| `vendor.qcrild` | `/vendor/bin/hw/qcrild` | radio | radio cache inet misc audio log readproc wakelock oem_2901 |
| `vendor.qcrild2` | `/vendor/bin/hw/qcrild` | radio | radio cache inet misc audio log readproc wakelock oem_2901 |
| `vendor.qcrild3` | `/vendor/bin/hw/qcrild` | radio | radio cache inet misc audio log readproc wakelock oem_2901 |
| `display-color-hal-1-0` | `/vendor/bin/hw/vendor.display.color@1.0-service` | system | system |
| `nqnfc_2_0_hal_service` | `/vendor/bin/hw/vendor.nxp.hardware.nfc@2.0-service` | nfc | nfc |
| `qti_esepowermanager_service_1_1` | `/vendor/bin/hw/vendor.qti.esepowermanager@1.1-service` | system | nfc system |
| `alarm-hal-1-0` | `/vendor/bin/hw/vendor.qti.hardware.alarm@1.0-service` | system | system |
| `vendor.capabilityconfigstore` | `/vendor/bin/hw/vendor.qti.hardware.capabilityconfigstore@1.0-service` | system | system |
| `cryptfshw-1-0` | `/vendor/bin/hw/vendor.qti.hardware.cryptfshw@1.0-service-qti` | system | system |
| `vendor.qti.hardware.display.allocator` | `/vendor/bin/hw/vendor.qti.hardware.display.allocator-service` | system | graphics drmrpc |
| `vendor-factory-hal-1-0` | `/vendor/bin/hw/vendor.qti.hardware.factory@1.0-service` | system | system |
| `iop-hal-2-0` | `/vendor/bin/hw/vendor.qti.hardware.iop@2.0-service` | root | root readproc |
| `perf-hal-2-2` | `/vendor/bin/hw/vendor.qti.hardware.perf@2.2-service` | root | root readproc oem_2907 |
| `qseecom-service` | `/vendor/bin/hw/vendor.qti.hardware.qseecom@1.0-service` | system | system drmrpc |
| `qteeconnector-hal-1-0` | `/vendor/bin/hw/vendor.qti.hardware.qteeconnector@1.0-service` | system | system |
| `sensorscal-hal-1-0` | `/vendor/bin/hw/vendor.qti.hardware.sensorscalibrate@1.0-service` | system | system |
| `vendor.servicetracker-1-2` | `/vendor/bin/hw/vendor.qti.hardware.servicetracker@1.2-service` | system | system |
| `soter-1-0` | `/vendor/bin/hw/vendor.qti.hardware.soter@1.0-service` | system | system drmrpc |
| `tui_comm-1-0` | `/vendor/bin/hw/vendor.qti.hardware.tui_comm@1.0-service-qti` | system | system drmrpc |
| `vendor.wigig_hostapd` | `/vendor/bin/hw/hostapd` | wifi | wifi inet keystore |
| `pasr-hal-1-0` | `/vendor/bin/hw/vendor.qti.power.pasrmanager@1.0-service` | system | system |
| `secureelement-hal_1_2` | `/vendor/bin/hw/vendor.qti.secure_element@1.2-service` | system | system |
| `hctgps` | `/vendor/bin/hw/android.hardware.gnss@1.0-service` | gps | system gps radio |
| `wpa_supplicant` | `/vendor/bin/hw/wpa_supplicant` | default |  |
| `vendor.wigig_supplicant` | `/vendor/bin/hw/wpa_supplicant` | default |  |
| `hostapd_fst` | `/vendor/bin/hw/hostapd` | wifi | wifi |
| `vendor.ril-daemon2` | `/vendor/bin/hw/rild` | radio | radio cache inet misc audio sdcard_r sdcard_rw diag oem_2901 log |
| `vendor.ril-daemon3` | `/vendor/bin/hw/rild` | radio | radio cache inet misc audio sdcard_r sdcard_rw diag oem_2901 log |
| `vendor.audio-hal` | `/vendor/bin/hw/android.hardware.audio.service` | audioserver | audio camera drmrpc inet media mediadrm net_bt net_bt_admin net_bw_acct oem_2901 wakelock |

## HCT-specific coupling

The stock `init.hct.rc` modifies permissions for MCU/video/serial nodes including `/dev/mtc-car`, `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-*`, `/dev/ttyS*`, `/dev/ttyHS*`, `/dev/ttyV*` and `/dev/goc_serial`. It also starts multiple scripts from `/system/bin` in response to HCT properties. Replacing system while retaining vendor therefore requires either preserving those exact framework-side scripts or deliberately reimplementing each required feature.

The stock file grants several nodes mode `0666` or `0777`. Those permissions are evidence of the original behavior, not a policy to copy into the hybrid ROM. A new implementation should use narrow SELinux domains, ownership and Binder mediation.

## Cross-partition services

| Service | `/system` executable | Triggered/disabled |
|---|---|---|
| `vendor.move_data_sh` | `/system/bin/move_widevine_data.sh` | disabled |
| `hctqrear` | `/system/bin/qrear` | disabled |
| `hctcarbox` | `/system/bin/sd-reverse.sh` | disabled |
| `carboxlog` | `/system/bin/carboxlog.sh` | disabled |
| `hctlog` | `/system/bin/hctlog.sh` | disabled |
| `hctcopy` | `/system/bin/hctcopy.sh` | disabled |
| `hctinstall` | `/system/bin/hctinstall.sh` | disabled |
| `z-link` | `/system/bin/z-link.sh` | disabled |
| `sd-link` | `/system/bin/sd-link.sh` | disabled |
| `fscsdkbw123` | `/system/bin/fscsdkbw123` | disabled |
| `hctprecopy` | `/system/bin/hct_precopy.sh` | disabled |
| `ext_mount` | `/system/bin/ext_mount.sh` | disabled |
| `wbox_netinfo` | `/system/bin/wbox_netinfo.sh` | disabled |
| `loopback` | `/system/bin/loopback.sh` | disabled |
| `hctnetbox` | `/system/bin/car-netbox.sh` | disabled |
| `qmiproxy` | `/system/bin/qmiproxy` | disabled |
| `vendor.move_wifi_data` | `/system/bin/move_wifi_data.sh` | disabled |
| `dhcpcd_wlan0` | `/system/bin/dhcpcd` | disabled |
| `dhcpcd_bond0` | `/system/bin/dhcpcd` | disabled |
| `dhcpcd_p2p` | `/system/bin/dhcpcd` | disabled |
| `dhcpcd_wigig0` | `/system/bin/dhcpcd` | disabled |
| `iprenew_wlan0` | `/system/bin/dhcpcd` | disabled |
| `iprenew_bond0` | `/system/bin/dhcpcd` | disabled |
| `iprenew_p2p` | `/system/bin/dhcpcd` | disabled |
| `iprenew_wigig0` | `/system/bin/dhcpcd` | disabled |
| `dhcpcd_bt-pan` | `/system/bin/dhcpcd` | disabled |
| `iprenew_bt-pan` | `/system/bin/dhcpcd` | disabled |
| `qti-testscripts` | `/system/bin/sh` | disabled |
| `battery_monitor` | `/system/bin/battery_monitor` | disabled |
| `profiler_daemon` | `/system/bin/profiler_daemon` | disabled |
| `charger` | `/system/bin/charger` | automatic |
| `qlogd` | `/system/xbin/qlogd` | disabled |
| `bugreport` | `/system/bin/dumpstate` | disabled |
| `ap_reset` | `/system/bin/sh` | disabled |
| `smcinvoked` | `/system/bin/smcinvoked` | automatic |

## HCT device nodes

- `/dev/goc_serial`
- `/dev/mtc-360-0`
- `/dev/mtc-360-1`
- `/dev/mtc-360-2`
- `/dev/mtc-360-3`
- `/dev/mtc-av`
- `/dev/mtc-car`
- `/dev/mtc-cvbs`
- `/dev/mtc-dab`
- `/dev/ttyHS0`
- `/dev/ttyHS2`
- `/dev/ttyHS3`
- `/dev/ttyS1`
- `/dev/ttyS2`
- `/dev/ttyS3`
- `/dev/ttyS4`
- `/dev/ttyV0`
- `/dev/ttyV1`
- `/dev/ttyV2`
- `/dev/ttyV3`
- `/dev/ttyV4`
- `/dev/ttyV5`
- `/dev/ttyV6`
- `/dev/ttyV7`
