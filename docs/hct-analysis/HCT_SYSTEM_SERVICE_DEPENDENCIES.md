# Vendor-to-system executable dependencies

## Result

- Vendor init service references: **35**.
- Unique `/system` executable paths: **25**.
- Present in the matching stock system image: **11**.
- Missing even from the matching stock system image: **14**.

| Classification | Count |
|---|---:|
| `aosp-platform-component` | 3 |
| `boot-risk-missing-in-stock` | 1 |
| `hct-stock-component` | 8 |
| `stale-or-optional-hct-reference` | 6 |
| `stale-or-optional-vendor-reference` | 7 |

## Paths

| Path | Present | Type | Classification | Services |
|---|---|---|---|---|
| `/system/bin/battery_monitor` | no | — | `stale-or-optional-vendor-reference` | battery_monitor |
| `/system/bin/car-netbox.sh` | no | — | `stale-or-optional-hct-reference` | hctnetbox |
| `/system/bin/carboxlog.sh` | no | — | `stale-or-optional-hct-reference` | carboxlog |
| `/system/bin/charger` | yes | elf | `aosp-platform-component` | charger |
| `/system/bin/dhcpcd` | no | — | `stale-or-optional-vendor-reference` | dhcpcd_wlan0, dhcpcd_bond0, dhcpcd_p2p, dhcpcd_wigig0, iprenew_wlan0, iprenew_bond0, iprenew_p2p, iprenew_wigig0, dhcpcd_bt-pan, iprenew_bt-pan |
| `/system/bin/dumpstate` | yes | elf | `aosp-platform-component` | bugreport |
| `/system/bin/ext_mount.sh` | no | — | `stale-or-optional-hct-reference` | ext_mount |
| `/system/bin/fscsdkbw123` | yes | elf | `hct-stock-component` | fscsdkbw123 |
| `/system/bin/hct_precopy.sh` | yes | script | `hct-stock-component` | hctprecopy |
| `/system/bin/hctcopy.sh` | yes | script | `hct-stock-component` | hctcopy |
| `/system/bin/hctinstall.sh` | yes | script | `hct-stock-component` | hctinstall |
| `/system/bin/hctlog.sh` | yes | script | `hct-stock-component` | hctlog |
| `/system/bin/loopback.sh` | no | — | `stale-or-optional-hct-reference` | loopback |
| `/system/bin/move_widevine_data.sh` | no | — | `stale-or-optional-vendor-reference` | vendor.move_data_sh |
| `/system/bin/move_wifi_data.sh` | no | — | `stale-or-optional-vendor-reference` | vendor.move_wifi_data |
| `/system/bin/profiler_daemon` | no | — | `stale-or-optional-vendor-reference` | profiler_daemon |
| `/system/bin/qmiproxy` | no | — | `stale-or-optional-vendor-reference` | qmiproxy |
| `/system/bin/qrear` | yes | elf | `hct-stock-component` | hctqrear |
| `/system/bin/sd-link.sh` | yes | script | `hct-stock-component` | sd-link |
| `/system/bin/sd-reverse.sh` | no | — | `stale-or-optional-hct-reference` | hctcarbox |
| `/system/bin/sh` | yes | elf | `aosp-platform-component` | qti-testscripts, ap_reset |
| `/system/bin/smcinvoked` | no | — | `boot-risk-missing-in-stock` | smcinvoked |
| `/system/bin/wbox_netinfo.sh` | no | — | `stale-or-optional-hct-reference` | wbox_netinfo |
| `/system/bin/z-link.sh` | yes | script | `hct-stock-component` | z-link |
| `/system/xbin/qlogd` | no | — | `stale-or-optional-vendor-reference` | qlogd |

## Hybrid policy

Only present HCT components with a demonstrated required feature should be imported. Missing paths from disabled stock services are treated as stale/optional configuration, not as extraction failures. A missing executable referenced by an automatic service is a separate boot-risk finding and must be disabled or supplied deliberately.
