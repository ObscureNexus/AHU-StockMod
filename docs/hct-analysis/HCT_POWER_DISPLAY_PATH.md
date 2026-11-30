# HCT-Power- und Displaypfad

## Getrennte Zustände

| Zustand | belegter Mechanismus |
|---|---|
| Helligkeitswechsel | Key 332 → `IRsetBrightness()` → `cfg_backlight=` → Displayroutine |
| Backlight an/aus | Key 13 → `ctl_key=13` |
| OEM-Lockscreen | SystemUI kann `PowerManager.goToSleep()` plus `lockNow()` verwenden |
| Screen Clock/Screensaver | Key 519 bzw. `com.microntek.screensaver`; eigene App/Logik |
| Fahrzeug-Power | `CarManager`-State `carpower`, Reporttyp `power`, `rpt_power=`-Sequenz |
| ACC-Verzögerung | `cfg_acc_delay=` / `cfg_powerdelay=` |
| kompletter Reset | `ctl_reset=0`; nicht testen |

Diese Zustände sind nicht gleichbedeutend. Insbesondere ist Key 13 als Backlightsteuerung belegt, nicht als vollständiger Android-/MCU-Sleep.

## Helligkeit

Der Helligkeitszyklus verwendet die Stufen 10, 51, 102, 153, 204 und 255, speichert sie als `cfg_backlight` und sendet `SHOW_BRIGHTNESS_DIALOG`. `BLIGHT_SET` nimmt `level`, begrenzt den Wert intern auf 0…255 und ruft direkt die HCT-Backlightroutine auf.

Der Headlightzustand kommt als boolescher `CarManager`-State `headlight`. `UpdataHeadLight()` veröffentlicht `com.microntek.report.event` (`type=headlight`, `value` boolean). Zusätzlich liest `com.microntek.biglight.state` den Parameter `sta_ill=` und veröffentlicht `com.microntek.carlight` mit `state`.

## Fahrzeug-Power/ACC

ManagerService initialisiert sich aus `mCarManager.getStringState("carpower")`. Zustandsänderungen werden als `power` verarbeitet und über `com.microntek.report.event` gemeldet. Einige Kundenzweige verwenden nacheinander `rpt_power=true`, `wait` und `false`; dies ist ein MCU-Protokollzustand und kein sicherer manueller Schalter.

Die Zustände und veröffentlichten Integerwerte sind jetzt exakt belegt:

| CarPower-State | interner Wert | Folge |
|---|---:|---|
| `power_on` | `2` | Power-On-Routine, `rpt_power=true`, Screen-On-Broadcast, Wiederherstellung von WLAN/AP |
| `power_off` | `1` | Power-Off-Routine |
| `acc_off` | `0` | Power-Off-Routine und Speichern/Abschalten von WLAN/AP |
| `sleep` | `-1` | Screen-Off-Broadcast, Unmount-/Sleep-Routine |

Diese Events kommen im `/dev/ttyV2`-Protokoll aus der CarService-Gruppe 22 mit Untercodes 64 (`power_on`), 65 (`power_off`), 66 (`sleep`) und 73 (`acc_off`).

`ctl_acc_det=on|off`, `cfg_acc_delay=` und `cfg_powerdelay=` existieren, aber ihre genaue Wirkung hängt vom MCU-Protokoll ab. Sie sollten nicht experimentell geändert werden.

## Boot/Wake

`ManageService` wird beim Boot gestartet und startet Manager- und CAN-Dienste. ManagerService hält Zustände für Rückfahrkamera, Telefon und Screenlock vor und stellt nach deren Ende den Power-Screen-Zustand wieder her. Das spricht für OEM-Orchestrierung statt reinem Android-Doze.

## Offene Punkte

- ob ACC aus Apps einfriert, beendet oder das SoC schlafen legt
- MCU-Kommandos hinter `rpt_power` und `ctl_key=13`
- Wake-Quellen und Zeit bis Deep Sleep

Diese Punkte benötigen einen ACC-Zyklus mit Logcat, `dumpsys power`, Prozessliste und Property-Snapshot; statisch sind sie nicht sicher auflösbar.
