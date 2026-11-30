# HCT-Aufrufgraph

Legende: durchgezogene textuelle Kette = direkt im Code belegt; `[extern]` = nicht in den gelieferten APKs enthalten.

## Lautstärketaste

```text
Broadcast com.microntek.irkeyDown (keyCode 273/281)
  → MicrontekServer Receiver
  → DoPressKeyTask(273/281)
  → Handler Nachricht 11/10
  → MTCAdjVolume(up/down)
  → mCurVolume ± 1
  → setVolume(..., true)
  → CarManager/Audio/MCU [extern]
  → ShowVolumeDalog()
  → Broadcast com.microntek.VOLUME_CHANGED
  → SystemUI OEM-Lautstärkeanzeige
```

## Prozent-/Sprung-Lautstärke

```text
Broadcast com.microntek.VOLUME_SET
  ├─ type=add/sub → mCurVolume ± KEY_VOLMAX/10 (typisch ±3)
  └─ volume=P     → KEY_VOLMAX × P / 100
  → OnChangeVolume()
  → Audio/CarManager [extern]
```

## Lichttaste

```text
keyCode 332 → DoPressKeyTask → IRsetBrightness
            → cfg_backlight=<Stufe>
            → setBrightness [extern]
            → SHOW_BRIGHTNESS_DIALOG

keyCode 13  → DoPressKeyTask → setBackOnoff
            → CarManager.setParameters("ctl_key=13") [extern]
            → MCU/Display
```

## Lenkradlernen

```text
HCTWheelStudy UI
  → rpt_key_mode=swkey|cankey
  → empfangener Rohwert + gewählter Kurz-/Lang-Keycode
  → 24 × (raw, short, long)
  → CarManager.setParameters("cfg_swkey=" + 72er-Liste)
  → Framework/MCU-Persistenz [extern]
  → rpt_key_mode=normal
```

## CAN

```text
/dev/ttyV0 @ 38400 oder 127.0.0.1:8885 [extern]
  → HCTCanBus CanBusServer
  → Decoder/Customer-Profil
  → CarManager-Parameter und com.microntek/com.canbus Broadcasts
  → ManagerService / SystemUI / Fahrzeug-Apps
```

## Recent/Split

```text
Recent-Klick → 950-ms-Debounce → CommandQueue.toggleRecentApps()

Recent-Langdruck
  → Multiwindow- und resizeMode-Prüfung
  → toggleRecentApps()
  → 600 ms
  → Broadcast com.hct.split.screen
  → dynamischer Receiver in Launcher3QuickStep/RecentsActivity
  → OverviewActionsView.onSplitScreen()
  → TaskOverlayFactory.onSplit()
  → RecentsView.initiateSplitSelect(aktuell fokussierter Task)
  → Benutzer wählt zweite App

Broadcast com.microntek.splitscreen
  → gleiche Prüfungen
  → toggleRecentApps()
  → erneutes Senden desselben Intents
  → potenzielle Wiederholung (Laufzeitprüfung offen)
```

## Dual Display (separater Pfad)

```text
doppelter Mode-Key 256 innerhalb 600 ms
oder doppelter Home-Key 310 bei ro.product.dualhome.mode=1
  → HCTApi.switchDualScreen()
  → ActivityTaskManager Binder, Transaktion 94
  → MediaRouter Presentation-Display suchen
  → moveRootTaskToDisplay(Task, Display 0 ↔ zweiter Display)
  → com.microntek.difference.display (state=true|false)
```

Dieser Pfad ist ausdrücklich kein Split-Screen auf dem Hauptdisplay.
