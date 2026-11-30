# CarManager-Parameterlexikon

Die Firmwareanalyse belegt die komplette Transportkette: `CarManager` -> Binder `carservice` -> `CarService` -> JNI -> `/dev/mtc-car`. Die Bedeutungen stammen aus konkreten Aufrufstellen in `HCTManagerService.apk`, `framework.jar` und `services.jar`. Präfixe sind konsistent: `cfg_` Konfiguration, `sta_` Statusabfrage, `ctl_` unmittelbarer Steuerbefehl, `av_` Audio/Video und `rpt_` Report-/Betriebsmodus.

Es wurden 159 unterschiedliche literale Parameterformen in den derzeit dekompilierten Firmwareteilen gefunden. Dynamisch zusammengesetzte Werte kommen zusätzlich hinzu.

## Konfiguration (`cfg_`)

| Parameter | Verwendung / Bedeutung |
|---|---|
| `cfg_swkey=` | 72 Werte für 24 Lenkradtasten-Tripel |
| `cfg_key=` | allgemeine Tasten-/Panelkonfiguration |
| `cfg_touch=` | Touch-Konfiguration/Kalibrierung |
| `cfg_backlight=` | Helligkeitsstufe; gelesen und geschrieben |
| `cfg_brightness_max=` | konfiguriertes Helligkeitsmaximum |
| `cfg_maxvolume=` | OEM-Maximallautstärke |
| `cfg_vol_max_default=` | Default-Obergrenze |
| `cfg_acc_delay=` | ACC-Verzögerungsmodus |
| `cfg_right_view=` | Rechtskamera-/Right-view-Modus |
| `cfg_nightmode=` | Nachtmodus; Wert 20 wird in einem Headlight-Zweig gesetzt |
| `cfg_backscreenmode=` | Rück-/Zweitbildschirmmodus |
| `cfg_rear_camera=` | Rückfahrkamera-Konfiguration |
| `cfg_frontview=` | Frontkamera-Konfiguration |
| `cfg_360_dis=` | 360°-Anzeige aktiviert |
| `cfg_canbus=`, `cfg_cansub_0…12=` | CAN-Typ und Subkonfigurationen |
| `cfg_wheelstudy_type=` | Typ der Lenkradtasten-Lernfunktion |
| `cfg_advchip=` | `0` bedeutet kein CVBS/Advanced-Chip; andere Werte setzen `cvbs_available=true` |
| `cfg_radio=` | Wert `1` deaktiviert die normale HCT-Radio-App; andere Werte aktivieren sie |
| `cfg_dvr=` | `0` USB-/Standard-DVR, `1` CVBS-DVR, `2` beide, andere Werte beide aus |
| `cfg_dab=` | DAB-Variante; `2` normale DAB-App, `3` YHS-Serial statt YHS-USB |
| `cfg_rear_panel=` | aktiviert auf älteren Android-Versionen die Rear-Panel-App |
| `cfg_carbox_hdmi=` | Wert `1` aktiviert den HDMI-/Cursor-Schalterpfad |
| `cfg_dvd=`, `cfg_dtv=`, `cfg_ipod=`, `cfg_bt=`, `cfg_tpms=` | vorhandene/aktivierte Hardwaremodule |
| `cfg_led=`, `cfg_led_type=`, `cfg_led_multi=` | Tasten-/Panelbeleuchtung |
| `cfg_beep=` | Tastentonkonfiguration |
| `cfg_mirror=` | Spiegelungsoption |
| `cfg_powerdelay=` | Power-/Abschaltverzögerung |
| `cfg_factory=`, `cfg_factory_ext=`, `cfg_factory_part=…` | Factory-Daten bzw. Teilabfragen |
| `cfg_user=`, `cfg_org=` | Benutzer-/Originalkonfiguration |
| `cfg_password=`, `cfg_password2=`, `cfg_password_ext=…` | Factory-Passwortdaten; sensibel |

## Status (`sta_`)

| Parameter | Bedeutung |
|---|---|
| `sta_mcu_version=`, `sta_mcu_ver=`, `sta_mcu_versub=`, `sta_mcu_date=`, `sta_mcu_time=` | MCU-Identität und Zeit |
| `sta_mcu_type=`, `sta_mcu_o=` | MCU-/Originalpaneltyp |
| `sta_mcu_type=` | zusätzlich exakt: `1` = MCU-G-Pfad, `5` = MCU-J-Pfad |
| `sta_mcu_o=` | `yes` kennzeichnet Originalpanel |
| `sta_ill=` | String `true` wird als Headlight/Licht an in den CarService-State übernommen |
| `sta_driving=` | String `true` wird als `handbrake=true` veröffentlicht; OEM-Benennung ist missverständlich |
| `sta_orientation=` | `0`, `1` oder `2`; wird als Orientation-State veröffentlicht |
| `sta_aux=` | String `true` wird als AUX verfügbar/aktiv veröffentlicht |
| `sta_car=` | komma-separierte Antwort; erstes Feld: `0=acc_off`, `1=power_off`, `2=power_on` |
| `sta_sleep_enable=` | `false` verhindert im PowerManager den HCT-Sleep-Pfad; Standardannahme ist `true` |
| `sta_power=` | Powerstatus |
| `sta_360=` | `true` oder `2` bedeutet 360°-Hardware vorhanden; `2` kennzeichnet HZC-Variante |
| `sta_dsp=`, `sta_audio_chip=`, `sta_radio_chip=` | Audio-/DSP-/Radiotyp |
| `sta_dsp_ver=` | DSP-Generation; `v5` aktiviert 31 statt 15 DSP-Modi |
| `sta_dvd=`, `sta_ipod=`, `sta_mfi=` | Medienhardwarestatus |
| `sta_touch_info=`, `sta_touch=`, `sta_panel_ctl=` | Touch-/Panelinformationen |
| `sta_bat_info=` | Batterieinformation |
| `sta_car_amp=` | Fahrzeugverstärkerstatus |
| `sta_video_signal=`, `sta_cvbs_out=`, `sta_cvbs_setting=` | Video-/CVBS-Status |
| `sta_function=N` | nummerierte Featureflags; Semantik je Aufrufstelle verschieden |

### Belegte `sta_function`-Nummern

| Abfrage | belegte Verwendung |
|---|---|
| `sta_function=18` | Wert `1` aktiviert Screen-Clock/Screensaver-Unterstützung |
| `sta_function=24` | Defaultwert für GPS-/Telefon-Mixlautstärke |
| `sta_function=30` | Wert `1` aktiviert die HDMI-App |
| `sta_function=41` | Wert größer `0` aktiviert LED-Settings |
| `sta_function=44` | XLY1-spezifische Initialisierung von Lautstärke, EQ, Balance, Rear-Volume und GPS-Gain |

### Belegte Factory-Teilfelder

| Abfrage | Verwendung |
|---|---|
| `cfg_factory_part=100,1` | CarPlay-Typ/CarPlay-Aktivierung |
| `cfg_factory_part=104,1` | Wert `1` deaktiviert die AV-IN-App |
| `cfg_factory_ext_part=0,1` | HiCar |
| `cfg_factory_ext_part=1,1` | EasyConnection |
| `cfg_factory_ext_part=5,1` | Mirroring/CPAA-bezogene Option |
| `cfg_factory_ext_part=6,1` | DLNA |
| `cfg_factory_ext_part=18,1` | Lüfter-/Fan-App |
| `cfg_factory_ext_part=19,1` | Android Auto |
| `cfg_factory_ext_part=20,1` | CarLife |

Die übrigen Teilfelder `4`, `98` und weitere sind zwar belegt, ihre Semantik ist aus der jeweiligen Aufrufstelle noch nicht eindeutig genug.

## Steuerung (`ctl_`)

| Parameter | Wirkung / Risiko |
|---|---|
| `ctl_key=<code>` | leitet OEM-Key an Hardware/Framework; bekannte Werte u. a. 13, 257, 295, 332, 342, 800 |
| `ctl_beep=1` | Beep auslösen |
| `ctl_backview_vol=` | Lautstärke bei Rückfahrkamera |
| `ctl_acc_det=on|off` | ACC-Erkennung umschalten; hohes Risiko |
| `ctl_reset=0` | Reset/Reboot-Pfad; nicht testen |
| `ctl_tmode=` | Test-/Touchmodus; nicht ohne Protokollkenntnis ändern |
| `ctl_lcd=` | LCD-Steuerung; Bedeutung offen |
| `ctl_canbus_list=`, `ctl_canbus_menu_list=` | CAN-Menü-/Listenauswahl |
| `ctl_dtv_list=`, `ctl_dab_list=` | Medienlistensteuerung |

## Audio/Video (`av_`)

| Parameter | Bedeutung |
|---|---|
| `av_volume=` | normale OEM-Lautstärke, intern skaliert |
| `av_phone_volume=` | Telefonlautstärke |
| `av_default_volume=` | Start-/Defaultlautstärke |
| `av_mute=true|false` | Mutezustand |
| `av_balance=` | Balance/Fader-Daten |
| `av_eq=` | EQ-Daten |
| `av_sub=` | Subwooferdaten |
| `av_lud…` | Loudness |
| `av_gain=` | Audio-Gain |
| `av_channel_enter=`, `av_channel_exit=` | Quellenfokus betreten/verlassen |
| `av_gps_gain=`, `av_gps_backvol=`, `av_gps_phone=` | Navi-Mix/Gain/Telefoninteraktion |
| `av_gps_switch=`, `av_gps_monitor=`, `av_gps_autorun=`, `av_gps_ontop=` | Navigationsteuerung |
| `av_voiceprompt_package=`, `av_voiceprompt_on=` | Sprachansagen-Routing |
| `av_phone=`, `av_phone_sim=`, `av_phone_carplay=` | Telefonzustände: `in`, `out`, `answer`, `hangup` |

## Reportmodi (`rpt_`)

| Parameter | Bedeutung |
|---|---|
| `rpt_key_mode=normal|key|swkey|cankey|touch` | Art der Key-/Lernereignisse |
| `rpt_power=true|false|wait` | Power-Reporting bzw. Power-Sequenz |
| `rpt_touch_win=` | Touchfenster-Reporting |
| `rpt_media_safemounted=start|end` | Markierung um Storage-Mount-Abfrage |
| `rpt_service_ready=true` | `CarService` meldet dem Treiber abgeschlossene Initialisierung |
| `rpt_boot_complete=true` | wird nach Android `BOOT_COMPLETED` an den Treiber gemeldet |
| `rpt_boot_dexopt=` | meldet Dexopt-/Bootfortschritt aus dem PackageManager |
| `rpt_time=` | Zeitübertragung, insbesondere für MCU-J |

## Risikoarme reine Leseabfragen

Für die praktische Validierung eignen sich zunächst ausschließlich:

```text
sta_mcu_version=
sta_mcu_ver=
sta_mcu_type=
sta_mcu_o=
sta_dsp=
sta_dsp_ver=
sta_car_amp=
sta_360=
sta_driving=
sta_ill=
sta_orientation=
sta_aux=
sta_car=
sta_sleep_enable=
cfg_advchip=
cfg_maxvolume=
cfg_vol_max_default=
cfg_backlight=
```

Auch Leseabfragen durchlaufen einen `ioctl`, sind anhand der Firmware aber eindeutig vom Schreibpfad durch das gesetzte Bit `0x10000` getrennt.

## Sicherheitsbefund

Ein Receiverpfad reicht ein String-Extra `parameter` direkt an `CarManager.setParameters()` weiter. Trotz nun bekannter Frameworkimplementierung ist dieser Pfad zu mächtig für Tests: Er könnte beliebige `ctl_`, `cfg_` oder Updateparameter erreichen. Er wird daher bewusst nicht als Shell-Befehl dokumentiert.
