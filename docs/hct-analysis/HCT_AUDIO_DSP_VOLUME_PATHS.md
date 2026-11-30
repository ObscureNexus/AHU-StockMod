# Audio, DSP und Lautstärke im HCT-Stock (offline analysiert) und Nachbau-Stand

Stand: 23. November 2026. Quelle: LF2-Images (`services.jar`, `libandroid_servers.so`, `HCTManagerService.apk`, `LFAmpSetup.apk`, `HCTSystemUIMsm13.apk`, Vendor-Audio-HAL), gelesen mit den Dex-/ELF-Werkzeugen des Projekts. Nichts am Gerät geprüft.

## Kernaussage
Das Qualcomm-Audio (DSP-Firmware, `/vendor/lib/rfsa/adsp`, ACDB, Audio-HAL) ist im Vendor-Teil enthalten und unverändert. **Die Fahrzeug-Audiosteuerung (Verstärker, EQ, Loudness, DTS, Filter, Delay, Balance, Lautstärke zur MCU) liegt dagegen komplett im Stock-Framework (`CarService` in `services.jar`) und in `HCTManagerService`. Beides ist im neuen Android-14-Build nicht enthalten.** Der Vendor-Audio-HAL kennt keine MCU-Befehle (keine `mtc`/`/dev`-Strings in `audio.primary.trinket.so`).

## Die Kette (Stock)
```
MCU-Hardware-Tasten ──serielles Rahmenformat──► /dev/ttyV2 ──► CarService.DataProc/cmdProc
      (Start 0xFA, 2-Byte-Länge, cmd1/cmd2)              ├─ SystemKey(): KeyEvent per InputManager.injectInputEvent
                                                          └─ dispatchCallback(): Status/Events an Apps (CarPower, CarApp, CanBus, Dvd, Dab,
                                                             Radio freq/pi/tp/seek, TouchStudy, dsp_spk_vol, dsp_spk_delay, …)

Android-Lautstärke (AudioService) ─ VOLUME_CHANGED_ACTION / com.microntek.VOLUME_SET
      └► HCTManagerService (MicrontekServer): speichert Settings.System av_volume=, av_phone_volume=, av_default_volume=
              └► CarManager.setParameters("av_volume=N") ─► Binder "carservice" ─► CarService.native_setParameters
                      └► JNI: open("/dev/mtc-car"); ioctl(fd, strlen(s), s)   ──► Kernel-Treiber ──► MCU/Verstärker
Abfragen: ioctl(fd, strlen(q) | 0x10000, buf[3072]) → Antwort-String in buf

Beim Start: CarService.initDsp/initEQ/initHctDspInfo lesen sta_dsp_ver=, sta_dsp=, sta_car_amp=, ro.product.dspversion/dspconfig
und schieben gespeicherte EQ/Filter/Delay-Werte (Settings: KeyCTmode, KeyCustomEQ…, KeyLudGain, Filter/Delay/Gain-Strings) per av_eq=, av_dsp=, av_lud=, av_balance=, av_sub=, av_car_eq_balance= an die MCU.
EQ-/Verstärker-UI: `LFAmpSetup` (com.microntek.ampsetup) und `com.microntek.caramp` (falls aktiv).
```
Das Protokoll zum Kernel-Treiber ist trivial (Strings `key=value`, ioctl-Request = Länge). Der Aufwand liegt im Empfangspfad (`/dev/ttyV2`) und in `HCTManagerService`.

## Befehlsvokabular (Quelle der Strings)
- Lautstärke/Audio: `av_volume=`, `av_mute=`, `av_phone_volume=`, `av_default_volume=`, `av_channel[_enter|_exit]=`, `ctl_backview_vol=`, `cfg_maxvolume=`, `cfg_vol_max_default=`
- Navi-Mischung: `av_gps_gain=`, `av_gps_backvol=`, `av_gps_switch=`, `av_gps_monitor=`, `av_gps_phone=` (plus `av_gps_package/autorun/ontop`, `av_voiceprompt_package`: App-Steuerung)
- DSP/EQ: `av_eq=`, `av_lud=`, `av_dsp=`, `av_balance=`, `av_sub=`, `av_car_eq_balance=`, `cfg_password_dsp=`, Status `sta_dsp=`, `sta_dsp_ver=`, `sta_car_amp=`
- Nicht audio (bewusst ausgeschlossen): `ctl_key=` (MCU-Tastenemulation, u. a. 13/295/332 in SystemUI), `ctl_tmode=`, `cfg_*` (persistente MCU-Konfiguration), `rpt_*`.

## Nachbau-Stand (nur Code, KEIN Build, KEIN Gerätetest)
Umgesetzt in `qcm6125-hctgs-research/car-integration/hct-compat/` (Milestone 2, standardmäßig AUS):
1. `ParameterPolicy.AUDIO_WRITE`: Allowlist exakter Audio/DSP-Schlüssel mit strikten Wertformen (Ganzzahl, true/false, on/off, Integer-CSV, max. 160 Zeichen). `ctl_*`, `cfg_*`, App-/Paketschlüssel, Injektionsversuche bleiben gesperrt.
2. `service/jni/mtc_car_jni.c` + `MtcCarParameterBackend`: Brücke zu `/dev/mtc-car` exakt nach Stock-Protokoll; prüft die Allowlist ein zweites Mal.
3. `HctCarService` leitet nur `AUDIO_WRITE` weiter, nur wenn die Laufzeit-Sperre offen ist (`persist.librehu.hct.audio_write=true`) **und** `ro.librehu.hct.backend=mtc`. Standard bleibt `unavailable`/`replay` ohne Schreibzugriff.
4. Tests: Policy-Zusicherungen, Gate-Host-Test (`HctCarServiceHostTestMain`), Compile aller Quellen gegen Android-Stubs (`-Werror`), C-Syntaxcheck. Alle 105 Projekttests grün. Nicht geprüft: echte Soong-Kompilierung, JNI-Laden, Gerät.

## Noch NICHT nachgebaut (nötig, damit Lautstärke/Tasten/DSP wirklich funktionieren)
| Baustein | Inhalt | Aufwand/Risiko |
|---|---|---|
| Empfangspfad `/dev/ttyV2` | Rahmen parsen (`HctUtil.getFramePos`), `cmdProc` (~1000 Bytecode-Zeilen, dutzende Befehle), Hardware-Tasten via `injectInputEvent`, Status-Callbacks | hoch; ohne ihn keine Lenkrad-/MCU-Tasten, keine MCU-Ereignisse |
| `config_serialPorts` | Overlay `/dev/ttyV2` für `SerialManager`; Rechte/Label von `/dev/ttyV2` und `/dev/mtc-car` am Gerät prüfen (im Image keine Regeln gefunden) | gering, aber nur am Gerät verifizierbar |
| `HCTManagerService` | Lautstärke-/Strom-/Quellen-Manager (`android.microntek.service`, uid system). Portierbar als neu signierte Plattform-App; nutzt Android-13-Hidden-APIs → Laufzeitrisiko unter 14 | mittel–hoch |
| `LFAmpSetup` (+ ggf. `caramp`) | EQ-/Verstärker-UI, benötigt `sta_dsp*` und `av_*`-Pfade | mittel |
| SystemUI-Lautstärke | Nav-Leiste sendet `VOLUME_UP/DOWN` (AOSP-Lautstärke) → `VOLUME_CHANGED_ACTION` → HCTManagerService → `av_volume=`; kein `ctl_key` | gering, sobald HCTManagerService läuft |

**Entscheidung offen (Strategie für den Empfangspfad und HCTManagerService):**
A. *OEM-Code portieren:* Stock-`CarService`/`HctUtil` per R8 aus `services.jar` herauslösen und mit dem JNI-Shim in eine Plattform-App packen; `HCTManagerService.apk` neu signieren. Schnell, erhält alle Gerätevarianten-Eigenheiten; proprietärer OEM-Code, nur lokal verwenden.
B. *Clean-Room:* nur die benötigten Befehle selbst implementieren. Sauberer, aber langsam und fehleranfällig (Gerätevarianten `HZC25/HZC27`, `customer.sub`).
Empfehlung: A für den Empfangspfad, danach schrittweise Hardware-Tests mit geschlossenem Gate.
