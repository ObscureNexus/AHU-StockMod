# HCT-Codes im Passwortdialog (Settings → Auto → Factory Settings)

Quelle: `com.android.settings.hct.DialogSettings` in `HCTSettingsMsm13.apk` (Smali gelesen, Stand 23.11.2026).
**Nur aus dem Code abgeleitet, am Gerät nicht getestet.** Die Zuordnung Code → Wirkung ist heuristisch (Befehle nach dem Vergleich); einzelne Einträge können abweichen. Groß/Kleinschreibung: `adbon`/`adboff` werden mit `equalsIgnoreCase` verglichen.

Bestätigt vom Nutzer: Faktor-Code **126**; **adbon** (ADB + Entwicklermenü), danach **adbwf** (WLAN-ADB), dann Neustart.

## ADB / Entwicklung
| Code | Wirkung |
|---|---|
| `adbon` | `SettingsApplication.showDev=true`, setzt `sys.usb.configfs`, `sys.usb.config` → `mtp,adb` (nicht persistent, nach Reboot erneut eingeben) |
| `adbdev` | nur `showDev=true` (Entwicklermenü sichtbar) |
| `adbwf` | `sys.hct.wifi=adb` (WLAN-ADB per Init-Trigger) |
| `adboff` | `showDev=false`, `sys.rkadb.root=0` |
| `qcomlog` | ruft `/system/bin/opensu.sh` auf, schreibt `force_usb_mode` (Qualcomm-Log/USB-Modus) |
| `logcat`, `logcls`, `kmsg`, `radio`, `logapn`, `logcan` | Logs schreiben/löschen; `logcan` öffnet CanBus-Log |
| `hcttouch`, `hcttouch2` | Touch-Info (`sta_touch_info`), Zeigerposition (`pointer_location`) |

## Menüs
| Code | Wirkung |
|---|---|
| `126` (+ `318`, `0310`, `7104`) | Faktor-Menü (Passwortstufen) |
| `hct`, `m123456` | öffnen `com.hct.factory.Factory_Settings` |
| `HZC39`, `CSTBOX6` | führen zu `com.hct.factory` (Hinweis auf weitere Codes `7860`, `3368`) |
| `0109`, `AOM0712` | schalten `HZC_MENU2` / `HZC_MENU3` |
| `file1111`, `XLY` | öffnet Dateimanager `com.microntek.FileBrowser` |
| `carlogo`, `carlogo1`, `carlogo2`, `top` | Auto-Logo-Auswahl/-Prüfung |
| `v5555` | Video während der Fahrt (`DrivingVideoEN`) |
| `sinotech` | WLAN aus (`customer_FT_wifi_Disable`) |

**Hinweis – Video während der Fahrt:** In den HCT-Optionen gibt es die Einstellung „Video während der Fahrt nicht zulassen“. Solange sie aktiv ist, wird Hardware-decodiertes Video nicht normal angezeigt. Deaktivieren, dann läuft Video uneingeschränkt (am Gerät vom Nutzer bestätigt; der Menüpfad wurde nicht festgehalten). Der Code `v5555` (`DrivingVideoEN`) hängt vermutlich damit zusammen; diese Zuordnung stammt nur aus dem Code und ist ungetestet.

## MCU / Hardware – VORSICHT (MCU-Zugriffe sind im Projekt ausgeschlossen)
| Code | Wirkung |
|---|---|
| `keject`, `kpower`, `hctrotate` | MCU-Tasten `ctl_key=eject/power/7` |
| `swkey`, `dmcutch` | schreiben Lenkrad-Tasten-/Touch-Konfiguration (`cfg_swkey`, `cfg_touch`) |
| `jreset` | `rpt_jc_operation_cmd=2,1,0` an den MCU |
| `hctreboot` | Neustart per Broadcast `com.microntek.hctreboot` |
| `hctbtup`, `orgbtup` | **Bluetooth-Firmware-Update** (`com.microntek.bt.update`, `…ortbt.update`) |
| `canupdate` | CAN-Update (nicht untersucht) |

## Änderung im Mod-OTA
`SettingsActivity.doUpdateTilesList` ist gepatcht: das Entwickleroptionen-Tile ist immer aktiviert (statt `showDev`). Die Android-Entwickleroptionen selbst (`development_settings_enabled`, `adb_enabled`) bleiben in `/data` und werden von dem Patch nicht gesetzt.
