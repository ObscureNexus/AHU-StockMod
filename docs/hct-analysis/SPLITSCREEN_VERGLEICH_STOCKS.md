# Split-Screen: Vergleich der Stock-Firmwares (2026-11-29)

Methode: Offline, nur `system_ext`/`product`/`system` je Paket aus der Payload extrahiert; Dex-Strings von HCT-SystemUI und `Launcher3QuickStep` verglichen, `framework-res.apk` mit `aapt2` gelesen. **Nur String-/Ressourcenebene, kein Verhalten am Gerät geprüft.**

## Der XTRONS-V2-Weg (bekannt, siehe `HCT_SYSTEMUI_HOOKS.md`)
Recents-Langdruck → HCT-SystemUI prüft `hctSupportsMultiWindow` und `resizeMode` → öffnet Recents → nach 600 ms Broadcast `com.hct.split.screen` → Receiver in `Launcher3QuickStep` → `onSplitScreen()` → `initiateSplitSelect()` (normale AOSP-Split-Auswahl). Zusätzlich lauscht SystemUI auf `com.microntek.splitscreen` (`HCTCarTouch` sendet ihn).

## Ergebnis
| Paket | SystemUI-Strings gegen XTRONS V2 | `Launcher3QuickStep` gegen XTRONS V2 |
|---|---|---|
| XTRONS V1 (20260430) | identisch | ohne `hctSupportsMultiWindow` und `showSplitButton` |
| Dasaita V1 / V2.1 (20260811) | identisch | identisch |
| M.I.C. Android 13 (V1, V1 ohne CarPlay, V2, V2.1) | ohne `hct_desktop_mode`, `com.hct.cardockbar` (DockBarService) | ohne `hctSupportsMultiWindow` und `showSplitButton` |
| M.I.C. Android 12 (20240411) | anderes AOSP (12): kein `com.hct.split.screen` in SystemUI und Launcher; nur `com.microntek.splitscreen` | AOSP-12-Launcher, anderer Pfad |

- Alle Android-13-Pakete besitzen **denselben Umweg**: SystemUI sendet `com.hct.split.screen`, der Launcher empfängt ihn. Beide Teile sind in allen sechs Android-13-Familien vorhanden.
- `framework-res.apk`: `config_supportsSplitScreenMultiWindow` und `config_supportsMultiWindow` sind in **allen** Paketen `true` (auch Android 12), Freeform ist `false`.
- Unterschiede im Launcher (XTRONS V1, M.I.C.): Es fehlt die Prüfung `hctSupportsMultiWindow`/`showSplitButton`; die Split-Schaltfläche wird dort vermutlich nicht durch die HCT-Prüfung gesteuert. **Nicht am Gerät bestätigt.**
- APK-Hashes unterscheiden sich pro Paket (anderer Build), Größe gleich; innerhalb von Dasaita (V1 = V2.1) und M.I.C. Android 13 (alle vier) sind SystemUI und Launcher byte-identisch.

## Folgen für den Builder
- Der Patch `launcher3qs` (Recents-Grid) ist nur für das LF2-APK (`d0a20bdd…`) gültig und bleibt auf den anderen Paketen aus.
- Ein späterer Split-Tastenpatch müsste je Familie geprüft werden (Dasaita = XTRONS V2 in der Struktur, M.I.C. und XTRONS V1 ohne Launcher-Gate, Android 12 anderer Pfad).

## Nachtrag 2026-11-29: das Split-Gate `config_hct_supportsMultiWindow`
- `hctSupportsMultiWindow()` in `HCTSystemUIMsm13` (`CentralSurfacesImpl`) und `Launcher3QuickStep` (`OverviewActionsView`, `RecentsView`, `TaskOverlayFactory`, `SplitSelectSystemShortcut`) ruft `Resources.getSystem().getBoolean(0x111015f)` auf (Android 13; Android 12: `0x11100f5`) = `bool/config_hct_supportsMultiWindow` in `framework-res.apk`.
- Wert: Standard **false**, bei XTRONS (V1, V2) und M.I.C. nur beim Qualifier **1024x600** true. **Korrektur (2026-11-29, nach Auswertung aller Familien):** Dasaita setzt zusätzlich **`1280x720` = true** (und `1280x480` = false). Auf Dasaita-Geräten mit 1280x720-Panel ist das HCT-Split-Gate also schon an. Der Qualifier `WxH` wird gegen die Displaygröße in Pixeln verglichen (größere Kante zuerst); bei 1280x720 (XTRONS, laut Gerätedump 720x1280 Hochformat) greift er nicht. **Aus dem Code gelesen, am Gerät nicht bestätigt.**
- Folge: Recents-Langdruck (Long-Click-Listener nur bei true) und Split-Schaltfläche/-Verknüpfung im Launcher sind auf solchen Panels aus. Zusätzlich liefert das Gate den Eintrittspunkt für den `com.microntek.splitscreen`-Empfänger (Schleifenrisiko laut `HCT_SYSTEMUI_HOOKS.md`), der bei false sofort zurückkehrt.
- Weitere Framework-Werte (alle Pakete): `config_supportsMultiWindow` = true, `config_supportsSplitScreenMultiWindow` = true, `config_supportsNonResizableMultiWindow` = 0, `config_respectsActivityMinWidthHeightMultiWindow` = 0, `config_dockedStackDividerSnapMode` = 2 (nur 50:50), `config_dockedStackDividerFreeSnapMode` = false. `framework-res.apk` deklariert **keine** `<overlayable>`-Ressourcen.

### Bewertung eines Overlay-Patches
- **Machbar mit einem statischen RRO** (Ziel `android`, `isStatic`, in `/product/overlay`, mit `targetSdkVersion` < 29 oder ohnehin ohne Overlayable-Durchsetzung): `bool/config_hct_supportsMultiWindow` = true. Statische Framework-Overlays gelten auch für `Resources.getSystem()` (Zygote-Idmap). Optional `config_supportsNonResizableMultiWindow` = 1 (nicht skalierbare Apps).
- Der vorhandene `mod/make_overlay.py` baut bereits RROs für Launcher3QuickStep (Testschlüssel-Signatur); für `android` braucht es nur ein anderes Ziel und Ressourcenliste. Neue Ressource im Overlay wird per Name zugeordnet; `aapt2 link` gegen `android.jar` sollte durchlaufen, weil der Name im Overlay selbst definiert wird (noch nicht ausprobiert).
- **Kein Codepatch nötig**, um die HCT-Sperre aufzuheben. 50:50 ist bereits Standard; 60:40 bräuchte WMShell-Code (SystemUI) oder `SnapMode` 1 (Verhalten ungeprüft).
- **Risiken:** (1) Mit true wird der `com.microntek.splitscreen`-Pfad im SystemUI aktiv (Wiederholungsrisiko; vorher prüfen, wann `HCTCarTouch` ihn sendet). (2) Verhalten von `persist.product.small.window=true` zusammen mit Split ungeklärt. (3) Nur am Gerät beurteilbar; im Emulator lässt sich der RRO-Mechanismus (statisches Framework-Overlay → `Resources.getSystem()`) mit einer vorhandenen Ressource prüfen, nicht die HCT-Teile.

## Nachtrag 2026-11-29 (2): Qualifier der Overlays
Alle in den 1.2-Overlays geänderten Ressourcen haben in XTRONS V1/V2, Dasaita und M.I.C. dieselben Qualifier-Sätze (nur `config_hct_supportsMultiWindow` unterscheidet sich bei Dasaita, siehe oben). Weil im Emulator ein qualifizierter Eintrag des Ziels (dort `land`) einen unqualifizierten Overlay-Wert schlägt, setzen die Overlays ihre Werte jetzt für alle Qualifier des Ziels (`sw600dp`, `sw720dp`, `land`, `1920x1080`, beim Split-Gate zusätzlich `1280x480`). Emulator-Beleg: bei `wm density 160` (sw720dp) wird der `sw600dp`-Eintrag des Overlays gewählt (`cmd overlay lookup --verbose`).
