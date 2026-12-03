# HCT-Callback-Verträge

## Ziel und Quellen

Diese Analyse verbindet drei Ebenen, ohne Firmware auszuführen:

1. `framework.jar`: Transportvertrag von `CarManager` zum Android-Handler;
2. `services.jar`: Erzeugung von Eventtyp und `Bundle` in `CarService`;
3. gesicherte HCT-APKs: tatsächlich abonnierte Eventtypen und gelesene Keys.

Die DEX-Aufrufstellen wurden mit
`qcm6125-hctgs-research/tools/find_dex_callers.py` ermittelt. Die vollständige
Abonnementliste liegt zusätzlich in
`qcm6125-hctgs-research/generated/hct-callback-subscriptions.csv`.

## Relevanz für die erste sichere Testgruppe

| APK | Callback-Bedarf | Bewertung |
|---|---|---|
| `HCTControlInfo.apk` | kein `attach()` | synchroner `CarManager`-Zugriff reicht |
| `HCTControlSettings.apk` | kein `attach()` | synchroner `CarManager`-Zugriff reicht |
| `HCTWheelStudy.apk` | `SwStudyKey,CanStudyKey` | klar abgegrenzter Callback-Vertrag |

Damit müssen für den ersten Replay-/Ladetest nicht sämtliche MCU-Ereignisse
nachgebildet werden. Für WheelStudy genügen zunächst die folgenden Nachrichten:

| Event (`Message.obj`) | `Bundle["type"]` | `Bundle["value"]` |
|---|---|---|
| `SwStudyKey` | `key` | `int`, gelernter SWC-Key |
| `CanStudyKey` | `key_short` | `int`, kurzer CAN-Tastendruck |
| `CanStudyKey` | `key_long` | `int`, langer CAN-Tastendruck |

WheelStudy liest den Eventtyp aus `Message.obj` und die Nutzdaten ausschließlich
über `Message.getData()`. Das bestätigt direkt die aus `framework.jar`
rekonstruierte Handler-Belegung.

## Weitere belegte Verträge

| Verbraucher | Event | gelesene Felder |
|---|---|---|
| `PannelKeyStudy` | `PanelStudyKey` | `type="key"`, `value:int` |
| `TouchKeyStudy` | `TouchStudy` | `type="touch_key"`, `index:int` |
| `TouchKeyStudy` | `TouchStudy` | `type="touch_xy"`, `x:int`, `y:int` |
| `SystemUI CentralSurfacesImpl` | `CarEvent` | `type`; bei `battery` und `orientation` zusätzlich `value:int` |
| `SystemUI CentralSurfacesImpl` | `Appinfo` | `type="appinfo"`, `package`, `classname`, `title`, `reboot` |
| Broadcast `com.microntek.irkeyDown` über `CarService` | `KeyDown` | `type="key"`, `value:int` |
| `putDataChanage(type,value)` | `CarData` | `type:String`, `value:String` |

Weitere intern belegte `CarEvent`-Untertypen sind unter anderem `handbrake`,
`battery`, `orientation`, `screen_onoff`, `backview`, `aux`, `firststart`,
`gwakeup` und `mute`. Diese werden erst implementiert, wenn ein ausgewählter
Verbraucher sie tatsächlich benötigt; reine Analyse ist keine Freigabe für
MCU-Zugriffe.

## Umgesetzter Replay-Testpfad

Der AOSP-Kompatibilitätsdienst kann die drei WheelStudy-Verträge nun gezielt
und ohne Hardwarezugriff einspeisen. Der Broadcast-Empfänger ist nur im
Backend-Modus `replay` aktiv, mit `android.permission.DUMP` geschützt und lehnt
alle anderen Event-/Typ-Kombinationen sowie Werte außerhalb 0–65535 ab.

```sh
adb shell am broadcast --user 0 \
  -n org.librehu.hctcompat/.ReplayEventReceiver \
  -a org.librehu.hctcompat.action.REPLAY_STUDY_EVENT \
  --es event SwStudyKey --es type key --ei value 256

adb shell am broadcast --user 0 \
  -n org.librehu.hctcompat/.ReplayEventReceiver \
  -a org.librehu.hctcompat.action.REPLAY_STUDY_EVENT \
  --es event CanStudyKey --es type key_long --ei value 256
```

## Warum der Filter ein `contains()` ist

Die HCT-APKs übergeben häufig eine kommaseparierte Liste als einen String, etwa
`CarEvent,CarPower,KeyDown,CarApp,CarBox,Appinfo`. `CarManager` prüft daraufhin
`filterString.contains(eventType)`. Ein Gleichheitsvergleich würde daher fast
alle Ereignisse dieser Apps still verwerfen.

## Reproduzierbares Beispiel

```sh
python3 tools/find_dex_callers.py \
  docs/hct-analysis/HCTWheelStudy.apk \
  android.microntek.CarManager attach --context 10

python3 tools/inspect_dex_code.py \
  docs/hct-analysis/HCTWheelStudy.apk \
  'com.hct.wheelstudy.MainActivity$3' --method handleMessage
```
