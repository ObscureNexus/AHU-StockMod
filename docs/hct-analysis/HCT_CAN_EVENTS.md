# HCT-CAN-Ereignisse

## Transport

HCTCanBus liest primär `/dev/ttyV0` mit 38400 Baud über Androids versteckten `SerialManager`. TPMS-Kundenmodule verwenden `/dev/ttyV1`. Wenn der serielle Androiddienst nicht verwendet wird, verbindet sich die APK zu `127.0.0.1:8885`, sendet längenpräfixiertes JSON und registriert `CanBusData,CanBusAvm`.

## Exportierter CAN-Binder

`HCTCanBus.apk` exportiert `android.microntek.canbus.CanBusServer` mit Action `com.microntek.canbusserver`. Im Manifest ist keine Komponenten-Permission gesetzt. `onBind()` liefert `CanBusServiceInf.Stub`.

Risikoarme Leseoperationen sind unter anderem:

| Transaktion | Methode | Ergebnis |
|---:|---|---|
| 6 | `getOnOff()` | Klimaanlage an/aus |
| 8/9 | `getSeatHotLeft/Right()` | Sitzheizungsstufen |
| 10 | `getWindLoop()` | Umluftstatus/-modus |
| 11–15 | `getWindUp/Mid/Down/FrontMax/Rear()` | Luftverteilung und Defrost |
| 16–18 | `getModeAuto`, `getWindLevel`, `getWindLevelMax` | Automatik und Gebläsestufe |
| 19/20 | `getTempLeft/Right()` | Solltemperaturen |
| 21–25 | Einheit, AC, Rear-Lock, AC-Max, Dual | weitere Klimazustände |
| 26–32 | Fast/Loopa/Normal/Soft und Anzeige-Flags | erweiterte Klimazustände |
| 34 | `getAriFloatViewShow()` | Klima-Overlaystatus |
| 35 | `getAirConfig()` | Klima-Konfigurationsarray |
| 38 | `getCanParameters(String)` | CarManager-Parameter lesen |
| 39 | `getCanbusType()` | aktiver CAN-Decodertyp |
| 40 | `getCanbusConfig()` | Konfigurationsarray |

`getCanbusConfig()` liefert mindestens `[CAN-Typ, Fahrzeugtyp, Vordertür-Konfiguration, Hintertür-Konfiguration, Klima-Konfiguration]`; das Array besitzt insgesamt 16 Stellen.

Die Transaktionen 1, 4, 33, 36 und 37 schreiben oder senden Daten. Insbesondere 36 (`sendCanbusData`) schreibt rohe Bytes auf den CAN-Transport und darf nicht experimentell aufgerufen werden.

Da es sich um einen gebundenen App-Service und nicht um einen globalen ServiceManager-Dienst handelt, ist er nicht mit einem einfachen `service call` erreichbar. Eine spätere Diagnose-App kann ihn explizit binden und ausschließlich die Lesemethoden verwenden.

## Android-seitig sichtbare Zustände

| Zustand | Darstellung / Weitergabe |
|---|---|
| Rückwärtsgang | `CarManager`-State `backview`; Report `type=backview`, boolean |
| Handbremse | State `handbrake`; Report `type=handbrake`, boolean |
| Scheinwerfer | State `headlight`; Report `type=headlight`, boolean; außerdem `sta_ill=` / `com.microntek.carlight` |
| Fahrzeug-Power | State `carpower`; Report `type=power`, boolean |
| allgemeine Keys | CarManager-Event `type=key`, int `value` |
| Türen | Broadcast enthält `doorinfo` als sechs Werte für Front links/rechts, hinten links/rechts, Motorhaube und Kofferraum; Seitentausch konfigurierbar |
| Parksensor/Radar | serialisierbare `Radar`-/Byte-Daten an exportierte Overlay-Services |
| Klima | serialisierbares `AirCondition`-Objekt an `AirServer` |
| BSD | Extras `BSD_LEFT`, `BSD_RIGHT`, `canbustype` an `BsdServer` |
| Warnungen | serialisierbares `warningdata` an `WarningServer` |
| TPMS | kundenspezifisch über `/dev/ttyV1` und Overlay/App-Pfade |

## Exportierte Overlay-Services und Eingaben

| Service | relevante Extras |
|---|---|
| `AirServer` | `canbustype`, `airdata` (`Serializable`) |
| `DoorServer` | `doordata` (`Serializable`) |
| `RadarServer` | `canbustype`, `customerSub`, `radardata` (`Serializable`) |
| `ParkServer` | `canbustype`, `park` (Bytearray/Serializable) |
| `BsdServer` | `canbustype`, `BSD_LEFT`, `BSD_RIGHT` |
| `WarningServer` | `warningdata` (`Serializable`) |

Obwohl diese Services manifest-exportiert sind, lassen sich die proprietären serialisierten Klassen mit `am startservice` nicht sinnvoll erzeugen. Sie sind keine einfachen Shell-APIs.

## Medien- und Telefonintegration

CanBusServer verarbeitet außerdem BT-Verbindungsstatus und Telefonnummer sowie Medienmetadaten/Positionen (`name`, `artist`, `album`, `all`, `cur`, `time`, `playMode`). Damit können Kombiinstrument-/CAN-Displays Radio-, Musik- und Telefoninformationen erhalten. Dies ist überwiegend Android → CAN und nicht zwingend ein aus dem Fahrzeug gelesener Zustand.

## Variantenproblem

Die APK enthält zahlreiche Customer-/Fahrzeugdecoder. Das Vorhandensein eines Decoders beweist nicht, dass er beim IQP94M245P aktiv ist. Maßgeblich sind `cfg_canbus=`, `cfg_cansub_*`, `canbustype` und die zur Laufzeit instanziierte Customer-Klasse. Diese Werte müssen auf dem Gerät ausgelesen werden, bevor fahrzeugspezifische Bytezuordnungen belastbar sind.

Belegte Subfelder:

| Parameter | Verwendung |
|---|---|
| `cfg_cansub_1=` | Fahrzeugtyp |
| `cfg_cansub_3=` | CAN-Key-Modus |
| `cfg_cansub_6=` | Vordertür-Konfiguration |
| `cfg_cansub_7=` | Klima-Konfiguration |
| `cfg_cansub_8=` | Hintertür-Konfiguration |
| `cfg_cansub_10=` | zweiter Fahrzeugtyp/Subtyp |
| `cfg_cansub_11=` | CAN-Customer-Variante |
| `cfg_cansub_12=` | Temperatureinheit |

## Praktisch nächster Test

Die fünf Statusabfragen über `com.microntek.request.event` sind sicherer als Roh-CAN- oder Service-Injektion. Danach kann man Licht, Handbremse und Rückwärtsgang kontrolliert ändern und ausschließlich die `report.event`-Antworten protokollieren.
