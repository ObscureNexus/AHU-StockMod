# Rückfahrkamera-, Frontview- und Rightview-Pfad

## Primäre Ereignisquelle

Der zentrale Zustand entsteht in `com.android.server.microntek.CarService`. Der Service liest `/dev/ttyV2` mit 38400 Baud. In Protokollgruppe 22 gelten:

| Untercode | Bedeutung |
|---:|---|
| 67 | Kameraansicht aktiv |
| 68 | Kameraansicht beendet |

Bei Untercode 67 bestimmt ein weiteres Datenbyte den Modus:

| Wert | `backview_mode` |
|---:|---|
| 1 | `backview` |
| 6 | `frontview` |
| 7 | `rightview` |
| andere | kein benannter Modus |

Unabhängig vom Modus wird der boolesche State `backview=true` gesetzt. Dadurch bedeutet der State technisch eher „priorisierte Fahrzeugkamera aktiv“ als ausschließlich „Rückwärtsgang eingelegt“.

## Android-Verteilung

```text
MCU-/CarService-Ereignis
-> CarManager-State backview + optional backview_mode
-> Callback CarEvent(type=backview, value=true/false)
-> HCTManagerService.UpdataBackView()
-> Broadcast com.microntek.report.event
   type=backview, value=<boolean>
-> Start/Ende der OEM-Kameraansicht
```

Beim Ende der Kameraansicht stellt `HCTManagerService` gegebenenfalls eine zuvor zurückgestellte Navigation oder App wieder her. Der Kamerapfad besitzt damit Priorität vor normalen App-Starts.

## CAN-Verknüpfung

`HCTCanBus.apk` liest den gemeinsamen `CarManager`-State `backview`. Während er aktiv ist, werden Radar-/Parkinformationen bevorzugt angezeigt. Fahrzeugdecoder können zusätzlich einen Lenkwinkel mit Broadcast `com.microntek.canbusbackview` und Extras `canbustype` sowie `lfribackview` senden.

Der CAN-Lenkwinkel löst nicht selbst den zentralen Backview-State aus; er ergänzt die bereits aktive Kamera-/Parkansicht.

## Video-Signal

CarService meldet separat `type=video_signal` und unterscheidet Kanäle wie `backview`, `avin` und `tv`. Kamera-Trigger und vorhandenes Videosignal sind daher zwei getrennte Zustände. Das erklärt mögliche Fälle mit schwarzer Kameraansicht trotz erkanntem Rückwärtsgang.

## Sichere Beobachtung

```sh
am broadcast -a com.microntek.request.event --es type backview
logcat -v threadtime | grep -E 'backview|frontview|rightview|video_signal|CarEvent|CarPower'
```

Nur beobachten und den Rückwärtsgang am Fahrzeug normal einlegen. Keine Rohdaten an CAN, `/dev/ttyV2` oder den exportierten CAN-Binder senden.

