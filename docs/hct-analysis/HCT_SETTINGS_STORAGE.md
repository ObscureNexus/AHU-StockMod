# HCT-Persistenz und Zustandsablage

## Nachgewiesene Speicherklassen

| Klasse | Beispiele | Einordnung |
|---|---|---|
| CarManager `cfg_*` | `cfg_swkey`, `cfg_backlight`, CAN-, Kamera-, LED-, Factorywerte | persistente OEM-/MCU-Konfiguration; genauer Speicherort extern |
| CarManager `sta_*` | MCU-Version, Licht, DSP, Batterie, Hardwarestatus | überwiegend Laufzeit-/Hardwarestatus |
| CarManager `av_*` | Lautstärke, Mute, Balance, Navi-Gain, Telefonzustand | Audiozustand; teils persistent, teils transient |
| CarManager `rpt_*` | Key-Lernmodus, Powersequenz | transienter Report-/Betriebsmodus |
| `Settings.System` | OEM-UI-Werte, Appauswahl, Screen-/Window-Konfiguration | Android SettingsProvider-Datenbank |
| System Properties | Customer, Rotation, Small-window, aktive Paketnamen | Boot-/Vendor- oder Laufzeitzustand |

## WheelStudy

WheelStudy verwendet keine eigene SharedPreferences-Datei für das Mapping. Es liest/schreibt `cfg_swkey=` als 72er-Liste über CarManager. Während des Lernens wird nur `rpt_key_mode` umgeschaltet.

## Audio

Der aktuelle UI-Wert wird je nach Betriebsart auch über `Settings.System` gelesen; die eigentliche Hardwarelautstärke geht als `av_volume=` beziehungsweise `av_phone_volume=` an CarManager. Damit existieren mindestens zwei Zustandsebenen, die synchronisiert werden müssen.

## Factory-/Touchdaten

Der Update-/Importcode schreibt strukturierte Ergebnisse nach `cfg_factory`, `cfg_factory_ext`, `cfg_user`, `cfg_touch`, `cfg_key`, `cfg_org` und teilweise `cfg_swkey`. Diese Werte können umfangreiche Gerätekonfiguration ersetzen. Vor Änderungen ist immer der vollständige Originalwert zu sichern.

## Noch unbekannt

Nicht aus den APKs bestimmbar ist, ob `cfg_*` in MCU-NVRAM, einer Datei unter `/data`, einer Vendor-Datenbank oder mehreren Ebenen gespiegelt wird. Dafür werden die `CarManager`-Implementierung und Dateisystemvergleiche vor/nach einer harmlosen Änderung benötigt.
