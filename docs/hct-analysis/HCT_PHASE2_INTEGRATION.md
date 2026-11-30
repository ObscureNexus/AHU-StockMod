# Phase 2: sichere HCT-APK-Kandidaten im AOSP-Hybrid

## Kandidaten und Integritätsnachweis

Die APKs wurden erneut read-only direkt aus `system.img` extrahiert. Die Hashes
stimmen mit den bereits gesicherten Analyseexemplaren überein.

| Modul | Paket | Größe | SHA-256 |
|---|---|---:|---|
| `HCTControlInfo` | `com.microntek.controlinfo` | 2.907.448 | `3abccf7cc4ecb4243232ae377da1b124eb6487b747a0eeae1bac45f545953209` |
| `HCTControlSettings` | `com.microntek.controlsettings` | 2.880.697 | `7b8a9d9825301a5abd4f5eb539ad7d55f25d9af51d3f9f3f2c90c120e9fefed5` |
| `HCTWheelStudy` | `com.hct.wheelstudy` | 879.812 | `062c0e40a9fc571279e9259c302a006a089b67a3b15ed1dfd912c365baf6cbb3` |

Der private Extraktionsstand liegt unter
`qcm6125-hctgs-research/private/hct-phase2/`; `inventory.json` bindet Modul,
Quellpfad, Größe und Hash zusammen.

## Manifestvertrag

Alle drei APKs haben:

- keine Shared UID;
- `minSdkVersion=33`, `targetSdkVersion=26`, `compileSdkVersion=33`;
- `android:usesNonSdkApi=true`;
- keine `<uses-library>`-Abhängigkeiten;
- keine native Bibliothek und genau eine unkomprimierte `classes.dex`;
- im Stock-System den normalen Pfad `/system/app`, nicht `/system/priv-app`.

Damit können sie als normale vorinstallierte `system_ext/app`-Pakete laufen.
`usesNonSdkApi=true` deaktiviert für vorinstallierte System-Apps die Hidden-API-
Prüfung, ohne ihnen System-UID oder Plattformberechtigungen zu geben.

## Signaturen

Die Originalsignaturen werden beibehalten (`presigned: true`):

| APKs | SHA-256 des Signerzertifikats |
|---|---|
| ControlInfo, ControlSettings | `C8:A2:E9:BC:CF:59:7C:2F:B6:DC:66:BE:E2:93:FC:13:F2:FC:47:EC:77:BC:6B:2B:0D:52:C1:1F:51:19:2A:B8` |
| WheelStudy | `A4:0D:A8:0A:59:D1:70:CA:A9:50:CF:15:C1:8C:45:4D:47:A3:9B:26:98:9D:8B:64:0E:CD:74:5B:A7:1B:F5:DC` |

Eine Plattform-Neusignierung ist für diese Pakete nicht erforderlich und würde
ihren Berechtigungsumfang unnötig vergrößern. Die Soong-Module sind deshalb
weder `privileged` noch mit `certificate: "platform"` versehen. Dexpreopt ist
für den ersten Load-Test deaktiviert, damit die vorgefertigten APKs nicht
verändert werden.

## Erwartete Berechtigungsgrenzen

`MODIFY_AUDIO_SETTINGS` und das veraltete `GET_TASKS` sind normale Rechte.
`SET_PREFERRED_APPLICATIONS` und `SET_TIME_ZONE` werden normalen Apps dagegen
nicht erteilt. `WRITE_SETTINGS` und `SYSTEM_ALERT_WINDOW` unterliegen zusätzlich
AppOps bzw. Sonderregeln. Diese Einschränkungen sind für den ersten sicheren
UI-/Classloading-Test beabsichtigt.

Zusätzlich blockiert der Kompatibilitätsdienst weiterhin sämtliche mutierenden
`setParameters()`-Befehle. Daher kann WheelStudy im Replay-Test Ereignisse
anzeigen, aber noch keine Lenkradtastenwerte in MCU-/Factory-Konfiguration
schreiben. ControlSettings bleibt ebenfalls eine reine UI-/Lesetestfläche.

## Reproduzierbares Staging

```sh
python3 tools/stage_hct_artifacts.py \
  --manifest car-integration/hct-compat/proprietary/hct-import-manifest.csv \
  --system ../lf2-15_SC138_V2_13_\(20260717\)-ota/extracted-images/system.img \
  --output private/hct-phase2

python3 tools/stage_hct_compat_aosp.py \
  --aosp ../aosp-14.0.0_r75-minimal \
  --candidate-stage private/hct-phase2 \
  --replace
```

Das zweite Werkzeug prüft jeden APK-Hash gegen das private Inventar, bevor es
die Dateien und die drei `android_app_import`-Module in den AOSP-Baum übernimmt.
Ein Hashfehler bricht das Staging ab.

Im Testprodukt werden anschließend diese Fragmente eingebunden:

```make
$(call inherit-product, device/librehu/hct-compat/product/hct_compat.mk)
$(call inherit-product, device/librehu/hct-compat/product/hct_compat_replay.mk)
$(call inherit-product, device/librehu/hct-compat/product/hct_phase2_candidates.mk)
```

`hct_compat_replay.mk` gehört nur in das Emulator-/Benchprodukt, nicht in ein
späteres normales Fahrzeugimage.
