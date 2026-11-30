# Recovery erreichen, wenn das System im Bootloop hängt (XTRONS IQP94M245P / HCT LF2)

Stand 2026-11-23, vom Nutzer am Gerät ausprobiert (nicht von uns reproduziert).

## Verfahren (hat funktioniert, aber mühsam)
1. **RST** (Pin-Loch an der Front) mit einer Nadel **gedrückt halten**, bis das **Android-Logo** erscheint.
   Dabei bleibt der Bildschirm beleuchtet, zwischendurch leuchten die Touch-Tasten kurz auf.
2. Danach **RST noch einmal kurz drücken**. Ob dieser Schritt nötig ist, ist **unsicher** (der Nutzer ist sich nicht sicher).
3. Das Recovery-Menü erscheint („Android Recovery by HCT V13.1.0“; „Apply update from SD card or USB“, „Reboot to bootloader“, „Enter fastboot“, „View recovery logs“).

## Hinweise
- Die Front-Tasten (Vol/Home) hängen vermutlich am MCU und helfen nicht beim Bootloader. Das ist nicht belegt.
- Das normale Update erreicht das Recovery sonst über den Update-Dialog des Systems (USB-Stick mit `update.zip`).
- Von dort aus: die **originale** `update.zip` (Hersteller) einspielen = bekannter Rückweg; „Daten löschen“ nicht wählen.
- Recovery-Fehlercodes bei unseren Versuchen: 21 (`footer is wrong`, ZIP ohne Gesamtdatei-Signatur), 28 (`XZ_OPTIONS_ERROR`, XZ mit CRC64), 7 (hängender VAB-Zustand `Initiated`), 18 (Payload-Signatur ohne Metadaten-Signaturblock berechnen). Alle vier im Builder behoben; erst nach dem Neubau Nr. 4 ungetestet.

## Zusatzangaben von Gemini (Fremdquelle, **nicht überprüft**, vom Nutzer eingebracht)
Beschreibt „Methode 2“ (RST-Pinhole bei Touchscreen-Geräten); Zeitfenster sind Schätzungen.
1. Das echte RST-Loch finden (Rand der Blende, Beschriftung RST/RES). **Nicht MIC** – das ist das Mikrofon. Mit Zahnstocher oder Büroklammer bis zum weichen Klick.
2. Harter Reset: RST **15–20 s** gedrückt halten. In den ersten ~5 s wird der Bildschirm schwarz; um ca. Sekunde 15 blinken die Touch-Tasten-Lichter 3-mal oder gehen aus.
3. Kritischer Moment: In der Sekunde, in der die Lichter blinken oder der Bildschirm ganz aus ist, **loslassen**.
4. Auslösen, je nach Board:
   - A (Rockchip PX5/PX6/PX30): 1 s warten, dann RST 2–3 s halten, bis der Recovery-Text erscheint.
   - B (UIS7862 / Qualcomm / neuere IQ-Serie): warten, bis das **erste statische Boot-Logo** erscheint (2–3 s nach dem Loslassen), dann **RST einmal kurz (ca. 0,5 s) antippen**.
5. Zeitfenster ca. 1 s: zu früh = normaler Neustart, zu spät = wieder Bootloop; bis zu 3–5 Versuche möglich.
6. Bleibt der Bildschirm schwarz, mit einer Handylampe schräg auf das Display leuchten (Helligkeit evtl. 0).

Abgleich mit dem tatsächlichen Verhalten (Nutzer, 2026-11-23) – das passt zu Variante B: RST lange halten, Logo erscheint, noch einmal kurz RST.

**Korrekturen / Warnungen zu den Gemini-Angaben:**
- Das HCT-Recovery bedient sich anders als dort behauptet: Auf dem Bildschirm steht „Any button cycles highlight. Long-press activates.“ (Frontasten **und** Touch-Tasten sind für das Menü nutzbar, ob RST selbst zählt, ist ungeprüft).
- **„Wipe data/factory reset“ nicht auswählen.** Das löscht `/data` (alle Apps, Einstellungen, Daten) und behebt nur einen Bootloop durch Daten, nicht einen durch fehlerhaftes System. Rückweg ist stattdessen die originale `update.zip` über „Apply update from SD card or USB“.
