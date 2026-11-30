# HCT-SystemUI-Hooks

## OEM-Erweiterungen

- OEM-Lautstärkedialog und Verarbeitung von `com.microntek.VOLUME_CHANGED`
- Statusleisten-/Dockbar-Schaltflächen für Home, Recent, Lautstärke, Mute und Licht
- direkte `CarManager.setParameters("ctl_key=…")`-Aufrufe
- 360°-Schaltfläche über `com.canbus.degrees360`
- App-Titel-/Paketverfolgung über `sys.ship.package`
- Split-Screen-/Small-window-Sonderlogik
- Screen-Clock und kundenspezifische Lockscreen-Steuerung

## Recent

Ein normaler Recent-Klick ruft `CommandQueue.toggleRecentApps()` auf. Ein statischer Zeitstempel verwirft Klicks mit weniger als 950 ms Abstand. Zusätzliche Checks berücksichtigen Small-window-Pakete.

Der lange Druck:

1. prüft `hctSupportsMultiWindow()`;
2. findet die aktuelle App über `sys.ship.package`;
3. prüft deren RootTask-`resizeMode`;
4. sperrt konfigurierte Small-window-/Navigationspakete aus;
5. öffnet Recent;
6. sendet nach 600 ms `com.hct.split.screen`.

`hctSupportsMultiWindow()` verwendet auffällig eine interne Systemressource namens `config_dropboxmanager_persistent_logging_enabled`. Das ist vermutlich ein OEM-Reuse eines vorhandenen Boolean-Slots und kein semantisch passender AOSP-Schalter.

## Split-Screen-Broadcastpfade

SystemUI empfängt `com.microntek.splitscreen`, führt vergleichbare Prüfungen aus, öffnet Recent und ruft danach `sendBroadcastAsUser(intent, …)` mit demselben empfangenen Intent auf. Statisch ist damit eine erneute Zustellung an denselben dynamischen Receiver möglich. Ob Android/Receiver-Lebenszyklus dies praktisch zur Schleife macht, muss per Logcat geprüft werden. Bis dahin nicht aktiv senden.

Der nach einem Recent-Langdruck gesendete Broadcast `com.hct.split.screen` ist jetzt vollständig zugeordnet:

1. `HCTSystemUIMsm13.apk` öffnet die Übersicht und sendet den Broadcast nach 600 ms.
2. `Launcher3QuickStep.apk` registriert den Empfänger dynamisch in `com.android.quickstep.RecentsActivity.onCreate()`.
3. Der Receiver ruft `OverviewActionsView.onSplitScreen()` auf.
4. Das entspricht dem Druck auf die sichtbare Split-Schaltfläche und führt über `TaskOverlayFactory.onSplit()` zu `RecentsView.initiateSplitSelect()`.
5. Der aktuell fokussierte Recent-Task wird als erste Hälfte vorgemerkt; anschließend muss die zweite App ausgewählt werden.

Der direkte Broadcast funktioniert daher nur, solange `RecentsActivity` existiert, ein Task fokussiert ist, die Actions-Callbacks gesetzt sind und der OEM-Multiwindow-Schalter aktiv ist. Er startet nicht selbständig zwei vorgegebene Apps.

Der OEM-Multiwindow-Schalter ist die Systemressource `android.R.bool.config_dropboxmanager_persistent_logging_enabled`. Der ungewöhnliche Name ist offenbar nur ein von HCT wiederverwendeter Boolean-Slot.

## Dual Display ist nicht Split-Screen

Die Firmware klärt `HCTApi.switchDualScreen()` eindeutig: Eine HCT-Erweiterung des ActivityTaskManager sucht einen zweiten `MediaRouter`-Presentation-Display und verschiebt den aktuellen Root-Task mit `moveRootTaskToDisplay()` dorthin beziehungsweise zurück auf Display 0.

Damit bedeuten doppelter Mode-Key 256 und – bei passender Property – doppelter Home-Key 310 **Dual Display**, nicht Android-Split-Screen. Für die geteilte Ansicht auf dem Hauptdisplay bleiben Recent-Langdruck und `com.hct.split.screen` relevant.

## Licht und Screen

- Lichttaste normal: je nach Konfiguration `ctl_key=332`, Screen Clock oder Key 519.
- langer Druck: `ctl_key=13`; optional Lockscreenpfad bei `ro.product.lock.screen=true`.
- Lockscreenpfad: `PowerManager.goToSleep(..., reason 7)` plus `lockNow()`.

Damit sind Backlight, Screen Clock und Android-Lock drei getrennte Pfade.

## Lautstärke

Die Dockbar kann `com.microntek.setVolume` zum Anzeigen des OEM-Panels senden. Langer Druck bzw. Mute verwendet Keycode 258. `VOLUME_CHANGED` aktualisiert das Panel, ist aber nicht der eigentliche Hardware-Schreibpfad.

## Diagnoseplan ohne Änderung

Für die Split-Screen-Ursache genügen zunächst passive Daten:

```sh
logcat -v threadtime | grep -E 'CentralSurfaces|splitscreen|split.screen|Recent|ActivityTaskManager'
dumpsys activity activities
getprop sys.ship.package
getprop persist.product.small.window
```

Vor und nach einem normalen sowie langen Recent-Druck vergleichen. Keine `--windowingMode 3`- oder `com.microntek.splitscreen`-Injektion verwenden, bis der Wiederholungspfad geklärt ist. `com.hct.split.screen` kann dagegen gezielt getestet werden, nachdem die Übersicht vollständig sichtbar ist.
