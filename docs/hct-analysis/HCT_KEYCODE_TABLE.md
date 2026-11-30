# HCT-Keycode-Tabelle

Quelle ist primär `HCTWheelStudy` (`Util.studykeyvaules` und `canstudykeyvaules`). **Bestätigt** bedeutet, dass zusätzlich ein konkreter Laufzeitpfad in ManagerService/SystemUI gefunden wurde. **Symbolisch** bedeutet: OEM-Ressourcenname vorhanden, Funktion auf diesem IQP94M245P aber nicht separat bewiesen.

| Dezimal | Hex | OEM-Bedeutung | Status / Hinweis |
|---:|---:|---|---|
| 13 | 0x000D | Backlight an/aus | bestätigt: `ctl_key=13` |
| 256 | 0x0100 | Mode | bestätigt |
| 257 | 0x0101 | Play/Pause | symbolisch |
| 258 | 0x0102 | Mute | bestätigt |
| 260 | 0x0104 | Hoch | symbolisch |
| 263 | 0x0107 | Links | symbolisch |
| 264 | 0x0108 | Enter | symbolisch |
| 265 | 0x0109 | Rechts | symbolisch |
| 267 | 0x010B | Stop | symbolisch |
| 268 | 0x010C | Runter | symbolisch |
| 273 | 0x0111 | Lauter | bestätigt: exakt +1 |
| 276 | 0x0114 | Seek abwärts | symbolisch |
| 277 | 0x0115 | Select/Sound | bestätigt |
| 278 | 0x0116 | Seek aufwärts | symbolisch |
| 281 | 0x0119 | Leiser | bestätigt: exakt −1 |
| 283–291 | 0x011B–0x0123 | Ziffern 1–9 | CAN-Tabelle, symbolisch |
| 292 | 0x0124 | Ziffer 0 | CAN-Tabelle, symbolisch |
| 293 | 0x0125 | 10+ / 10E | CAN-Tabelle, symbolisch |
| 295 | 0x0127 | Eject | nur bei DVD-Konfiguration |
| 296 | 0x0128 | DVD | bestätigt, nur bei DVD-Konfiguration |
| 297 | 0x0129 | Radio | bestätigt |
| 298 | 0x012A | Loudness | bestätigt |
| 299 | 0x012B | Vorheriger Titel | symbolisch |
| 300 | 0x012C | Nächster Titel | symbolisch |
| 301 | 0x012D | Tune auf / Fast Back | CAN-Kontext abhängig |
| 302 | 0x012E | Tune ab / Fast Forward | CAN-Kontext abhängig |
| 303 | 0x012F | EQ | bestätigt |
| 304 | 0x0130 | Bluetooth | bestätigt |
| 305 | 0x0131 | Navigation | bestätigt |
| 306 | 0x0132 | APS | symbolisch |
| 308 | 0x0134 | Zurück | bestätigt: Android Back |
| 309 | 0x0135 | Menü | bestätigt |
| 310 | 0x0136 | Home | bestätigt; minimiert Vordergrund-App |
| 311 | 0x0137 | Tune ab | symbolisch |
| 312 | 0x0138 | Tune auf | symbolisch |
| 316 | 0x013C | Annehmen | bestätigt: Bluetooth-Pfad |
| 317 | 0x013D | Auflegen | symbolisch |
| 319 | 0x013F | AV-In/AUX | bestätigt |
| 320 | 0x0140 | TV | bestätigt, nur bei TV-Konfiguration |
| 321 | 0x0141 | Einstellungen | bestätigt |
| 327 | 0x0147 | Annehmen/Auflegen | bestätigt: Bluetooth-Pfad |
| 331 | 0x014B | Musik | bestätigt |
| 332 | 0x014C | Display/Helligkeit | bestätigt: Helligkeitszyklus |
| 333 | 0x014D | Frontkamera/360 | bestätigt |
| 335 | 0x014F | TA | CAN-Tabelle, symbolisch |
| 337 | 0x0151 | iPod | bestätigt |
| 338 | 0x0152 | AMS | symbolisch |
| 342 | 0x0156 | AVM | CAN-Tabelle, symbolisch |
| 344 | 0x0158 | Sprache | CAN-Variante |
| 345 | 0x0159 | NX | CAN-Tabelle, Bedeutung offen |
| 346 | 0x015A | NS | CAN-Tabelle, Bedeutung offen |
| 349 | 0x015D | Band | symbolisch |
| 359 | 0x0167 | Uhr | bestätigt |
| 365 | 0x016D | Recent | bestätigt: sendet Recent-Pfad |
| 384 | 0x0180 | Sprache | bestätigt |
| 519 | 0x0207 | Screen Clock | bestätigt; kein hartes Display-Aus |
| 768–771 | 0x0300–0x0303 | kombinierte CAN-Tasten | symbolisch; Ressourcennamen kontextabhängig |
| 782 | 0x030E | Next/Annehmen | symbolisch |
| 783 | 0x030F | Previous/Auflegen | symbolisch |
| 784 | 0x0310 | kombinierte CAN-Taste | symbolisch |
| 787 | 0x0313 | ZLink | bestätigt |
| 791 | 0x0317 | Amazon/Alexa | bestätigt |
| 792 | 0x0318 | Asuka AVM | bestätigt |
| 793 | 0x0319 | Asuka TPMS | bestätigt |
| 794 | 0x031A | Klimaanlage | symbolisch |
| 795 | 0x031B | Fahrzeuginfo | symbolisch |
| 796 | 0x031C | Fahrzeugeinstellungen | symbolisch |
| 800 | 0x0320 | Rotate | bestätigt |
| 802 | 0x0322 | Android Auto | bestätigt |
| 803 | 0x0323 | CarLife | bestätigt |
| 804 | 0x0324 | DLNA | bestätigt |
| 805 | 0x0325 | HiCar | bestätigt |
| 806 | 0x0326 | Mirror | bestätigt |
| 2048 | 0x0800 | Power | nur WheelStudy-Symbol; Wirkung hier nicht belegt |

## Weitere ManagerService-Keycodes

Diese stehen im Laufzeit-Switch, aber nicht zwingend in der normalen WheelStudy-Auswahl:

| Code | Funktion |
|---:|---|
| 336 | Movie |
| 339 | Screenshot |
| 353 | Radio-Variante |
| 360 | Front-/360-Variante |
| 362 | Sync |
| 514 / 515 | View/Kamera |
| 516 | SoundExpress |
| 517 | Touch-Key-Lernen |
| 520 / 521 | Radio-Varianten |
| 786 | EasyConnect |
| 788 | Bluetooth-Musik |
| 1160 | Recent-Variante |
| 1163 | Media |

## Persistenzformat

`cfg_swkey` besteht immer aus 72 Dezimalwerten:

```text
raw0,short0,long0,raw1,short1,long1,...,raw23,short23,long23
```

Null bedeutet unbelegt. Im CAN-Modus ist das erste Tripel `0,1,<canbustype>` und die gelernten Tasten beginnen beim zweiten Tripel. Vor jeder Änderung den vollständigen Originalstring sichern.
