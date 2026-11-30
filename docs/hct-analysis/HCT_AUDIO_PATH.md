# HCT-Audiopfad

## Lautstärke

```text
physische/OEM-Taste 273/281
→ MicrontekServer.DoPressKeyTask
→ Handler 11/10
→ MTCAdjVolume(1/0)
→ mCurVolume ± 1
→ setVolume
→ av_volume=<skalierter Wert> oder av_phone_volume=<Wert>
→ CarManager → Binder carservice → CarService JNI
→ ioctl auf /dev/mtc-car → HCT-Kerneltreiber/MCU
→ OEM-Dialog + VOLUME_CHANGED
```

`VOLUME_SET` ist ein separater Komfortpfad: `add/sub` verwendet normalerweise `KEY_VOLMAX/10`, `volume=N` interpretiert N als Prozent. Der Default für `KEY_VOLMAX` ist 30, kann aber aus `cfg_maxvolume=` überschrieben werden.

Der tatsächlich an `CarManager` übergebene Wert wird durch `HctUtil.mtcGetRealVolume()` skaliert. Android-Medienlautstärke und MCU-Lautstärke sind daher nicht zwangsläufig identische Zahlenräume.

## Mute

Keycode 258 führt in den Mute-Pfad. Der Zustand wird über `av_mute=true|false` an CarManager beziehungsweise bei einer Dockbar-Variante an `AudioManager.get/setParameters()` übergeben. Eine Lautstärkeänderung mit Richtung 2 synchronisiert/aktualisiert den Zustand, statt einfach ±1 zu rechnen.

## Audiofokus und Quellen

OEM-Quellen verwenden `av_channel_enter=<quelle>` und `av_channel_exit=<quelle>`. Gefundene Werte sind mindestens `line` und `sys`. Die Managerlogik führt eigene Paketlisten für Audioquellen, unter anderem Radio, DVD, Music, Movie, iPod, AV-In, TV und BT-Music. Das ist ein proprietärer Quellenmanager oberhalb von Androids normalem `AudioManager`.

Telefonzustände werden separat an die MCU gemeldet:

- `av_phone=in|out|answer|hangup`
- `av_phone_sim=…`
- `av_phone_carplay=…`

Während Telefonzuständen wechselt die Lautstärkedarstellung auf `av_phone_volume=`.

## Navigation und Sprachansagen

- `av_gps_gain=`: Navi-Gain
- `av_gps_backvol=`: Absenkung der Hintergrundquelle
- `av_gps_phone=`: Verhalten während Telefonie
- `av_gps_switch=on|off`
- `av_gps_monitor=on|off`
- `av_gps_autorun=on|off`
- `av_gps_ontop=true|false`
- `av_voiceprompt_package=` und `av_voiceprompt_on=true|false`

`com.microntek.prompt` setzt Paket und Zustand der Sprachansage. Ein Timeout schaltet `av_voiceprompt_on` nach dem vorgesehenen Ablauf wieder aus.

## DSP/EQ

`CarService` erkennt DSP-Hardware mit `sta_dsp=true`, die Generation mit `sta_dsp_ver=` und einen Fahrzeugverstärker mit `sta_car_amp=true`. `sta_dsp_ver=v5` erweitert den internen Modusraum von 15 auf 31.

Die tatsächliche Initialisierung verwendet nummerierte `av_dsp`-Unterkommandos:

| ID | aus den Settings-Schlüsseln belegte Funktion |
|---|---|
| `0` | EQ-Bänder/Klangkurve |
| `1` | Loudness an/aus plus Loudness-Gain |
| `2` | Bass-/Bassfilterwerte |
| `3` | `SPA`-Werte; genaue DSP-Bezeichnung noch offen |
| `4` | Balance/Fader beziehungsweise Delay-Modus älterer DSPs |
| `5` | Kanalpegel/Volume-Modus |
| `7` | Cutoff-Frequenzen |
| `8` | Subwoofer-Einstellungen |
| `10` | Custom-Gain-Werte |
| `11` | automatisches Delay oder manuelle Kanalpegel neuerer DSPs |
| `12` | Front-/Rear-/weitere Filterwerte |
| `13` | kombinierte Gain-, Mute- und Phaseninvertierungswerte |
| `14` | Auto-/manuelle Delay-Werte bei neueren DSPs |
| `15` | Filterfrequenzen und Filtertypen |
| `16` | Surround-Schalter und Surround-Modus |
| `20` | DTS-/Processing-/Phantom-Center- und Presetwerte |
| `255` | DSP-Protokoll-/Generationsauswahl, beobachtet mit Unterwerten `2`, `4`, `5`, `6` |

Die Zuordnung ist aus den jeweiligen Settings-Konstanten abgeleitet. Die exakte Byte-/Registersemantik hinter dem Kernel-Treiber bleibt offen.

## Nächste Belege

Für eine vollständige Rekonstruktion fehlen vor allem der Kernel-Handler von `/dev/mtc-car`, DSP-Datenblattformate und Laufzeitwerte von `dumpsys audio`. Factory-Gain-, Delay-, Filter- oder DSP-Werte dürfen nicht blind geschrieben werden; falsche Werte könnten Lautsprecher oder Verstärker gefährden.
