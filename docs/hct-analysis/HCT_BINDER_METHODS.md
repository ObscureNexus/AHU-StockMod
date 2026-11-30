# Binder- und Frameworkanalyse

Stand: 2026-11-16, ergänzt aus `framework.jar` und `services.jar` der Firmware `lf2-15_SC138_V2_13_(20260717)-ota`.

## Proprietärer CarService

`android.microntek.CarManager` verbindet sich mit dem Binder-Service `carservice`. Interface-Descriptor: `android.microntek.ICarService`. Der Server läuft als `com.android.server.microntek.CarService` im Systemframework. Die APK-Services mit `onBind() == null` sind zusätzliche Orchestrierungsdienste; der eigentliche Binder sitzt im System Server.

| Transaktion | Methode |
|---:|---|
| 1–7 | `putBoolean/Byte/Int/String/ByteArray/IntArray/StringArrayState` |
| 8–14 | entsprechende `get*State`-Methoden |
| 15 / 16 | Callback registrieren / entfernen |
| 17 | `setParameters(String)` |
| 18 | `getParameters(String)` |
| 19 | `putDataChanage(String, String)` |
| 20 | `dispatchMessage(String, Bundle)` |
| 21 / 22 | `setEqIdx(int)` / `getEqIdx()` |
| 23 / 24 | `setLud(boolean)` / `getLud()` |
| 25 / 26 | `setVideoOverSpeed(boolean)` / `getVideoEnable()` |

Zusätzliche proprietäre Transaktionen sind `4735828` (CarBox-Audio und Session-ID) und `4735829` (CarBox-Mausereignis).

## Berechtigungsbefund

In `setParameters()`, `getParameters()`, den State-Methoden und `onTransact()` ist keine explizite Permission- oder UID-Prüfung sichtbar. `carservice` fällt mangels eigenem Servicekontext auf `default_android_service`; die Firmware bootet jedoch mit SELinux permissive. Der Shell-Zugriff ist daher realistisch, muss aber praktisch bestätigt werden. `setParameters()` validiert nur, dass ein `=` vorhanden ist. `av_*` geht zusätzlich an `AudioManager`; danach wird der String an JNI weitergereicht.

## Exportierter HCTCanBus-Binder

`HCTCanBus.apk` exportiert `android.microntek.canbus.CanBusServer` mit Action `com.microntek.canbusserver`, ohne Komponenten-Permission. Descriptor: `android.microntek.canbus.aidl.CanBusServiceInf`.

| Transaktion | Methode/Gruppe |
|---:|---|
| 1 | `sendAirKeyDown` – schreibend |
| 2 / 3 | Callback registrieren/entfernen |
| 4 | Klimaabfrage aktiv an CAN senden – schreibend |
| 5–32 | Klima- und Sitzheizungszustände lesen |
| 33 | Klima-Overlayzustand setzen |
| 34 / 35 | Overlayzustand und Klimakonfiguration lesen |
| 36 | rohe CAN-Bytes senden – **nicht testen** |
| 37 | CAN-/CarManager-Parameter setzen – **nicht testen** |
| 38 | `getCanParameters(String)` |
| 39 | `getCanbusType()` |
| 40 | `getCanbusConfig()` |

Im Binder-Stub ist ebenfalls keine UID-/Permission-Prüfung sichtbar. Anders als `carservice` ist dies kein global registrierter ServiceManager-Service, sondern ein gebundener Android-Service. Für risikoarme Nutzung ist deshalb eine kleine Diagnose-App mit eingebetteter AIDL-Definition sinnvoll.

## ActivityTaskManager-Erweiterung

| Transaktion | Methode |
|---:|---|
| 94 | `switchDualScreen()` |
| 95 | `hasSecondScreenActivityTask()` |

Das ist **kein Split-Screen auf einem Display**. Die Implementierung sucht über `MediaRouter` einen zweiten Presentation-Display und verschiebt einen Root-Task mit `moveRootTaskToDisplay()` zwischen Display 0 und dem zweiten Display. Dabei wird `com.microntek.difference.display` mit `state=true|false` gesendet.

Voraussetzungen sind unter anderem ein ausgewählter MediaRouter-Ausgang, `Settings.System.dualswitch != 0` und eine geeignete Vordergrund-App. Der doppelte Mode-/Home-Key ruft diese Dual-Display-Methode auf.

## Native Grenze

`CarService` deklariert `native_setParameters(String)` und `native_getParameters(String)`. Die Registrierung ist als `register_android_server_microntek_CarService` im nativen Systemcode belegt. Beide Methoden verwenden `ioctl` auf `/dev/mtc-car`. Zusätzlich öffnet CarService `/dev/ttyV2` mit 38400 Baud für asynchrone MCU-Ereignisse.

Die Transaktionsnummern sind nun belegt. Rohe `service call`-Schreibbefehle sollten dennoch erst nach einem read-only Zugriffsversuch verwendet werden; Transaktion 17 kann beliebige MCU-Parameter verändern.
