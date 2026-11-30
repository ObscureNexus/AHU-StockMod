# ROCO K706: Gerätetest in Stufen (nur mit Ihrer Freigabe, nichts davon wurde bisher an einem Gerät ausgeführt)

Grundsatz: erst alles Lesende, dann das Kleinste Schreibende, dann das Riskante. Nach jeder Stufe anhalten und das Ergebnis prüfen. Vor Stufe 3 `RESCUE_K706.md` lesen.

## Stufe 0 - Vorbereitung (nur am PC)
- `brotli`, `openssl`, `e2fsprogs`, Java, `adb` installiert (Install-Hinweis erscheint sonst auf der Startseite).
- Schlüsseltresor gesichert: `roco-keys --backup <Ordner auf anderem Datenträger> --encrypt`, dann `roco-keys --verify-backup <Datei>`.
- Rettungsstick (Hersteller-Paket unter `QF\auto\update_auto.zip`) und SPD-Werkzeug mit PAC bereit.
- Paket gebaut und geprüft (Schritt 4; Umfang `safe`): `verify.json` zeigt `package_ok` und `chain_ok` true.

## Stufe 1 - nur lesen (Schritt 5 / `roco-pull`)
1. Netzwerk-ADB am Gerät einschalten (Port 9876, Werkscode-Weg laut Handbuch des Geräts), Adresse mit `[h]` setzen, `[c]` drücken.
   Erwartet: Root-Shell, `ro.qf.platform 7862`, Gerät K706, kein A/B, super 4299161600, eine lesbare Seriennummer (sonst eMMC-Kennung).
2. `[a]`: liest `recovery` und `vbmeta`. Erwartet bei einem Gerät mit fremdem Bootstrap: "NOT a clean stock pair" (richtig so). Dann mit `[s]` den unveränderten Stock-Ordner (`UIS7862/_DUMP/_stock`) als Vorlage wählen.
   Prüfen: 41943040 bzw. 1048576 Byte, Hash der gelesenen Dateien stabil bei einem zweiten Lauf.
3. Install-Schritt `[b]`: Sicherung der gerätespezifischen Partitionen (mit `/great`). Erwartet: alle Partitionen "verified on unit" (Gerät hat `sha256sum`) oder der Hinweis, dass es fehlt.
   Danach Sicherungsordner an einen zweiten Ort kopieren.
Abbruchgrund: Root-Shell fehlt, Größen weichen ab, Hash-Vergleich schlägt fehl.

## Stufe 2 - eine Datei schreiben (`[u]` bzw. `roco-push`)
- Schreibt nur `/data/QF/update.zip`. Erwartet: Größe und SHA-256 auf dem Gerät gleich. Danach liegt nichts anderes verändert vor; das Gerät läuft normal weiter.
- Zu prüfen: ist `/data/QF` vorhanden/lesbar, liegt eine alte `update.zip` dort (dann Rückfrage), reicht der Platz.
- Rückbau: `adb shell rm /data/QF/update.zip`.

## Stufe 3 - Gates prüfen (`[c]`, lesend)
Alle Punkte müssen "ok" sein. Besonders: Wipe-Flags, Firmwarestand von Gerät und Paket (Abweichung bewusst entscheiden), Paket schreibt keinen Bootloader/dtbo.

## Stufe 4 - Bootstrap und Update (`[f]`, riskant)
Nur wenn Stufe 1 bis 3 sauber waren und Rettungswege bereitliegen. Drei Bestätigungen, danach schreibt das Tool recovery + vbmeta, liest zurück und startet `reboot recovery`.
Beobachten (am Gerät, Bildschirm/Log): Das Gerät muss in das Recovery gehen (nicht ins normale System). Dort läuft die Installation mehrere Minuten, dann startet es neu.
Offene Fragen, die dieser Test beantwortet:
- Startet `reboot recovery` das Recovery? Nimmt das Recovery `/data/QF/update.zip` über `/cache/recovery/command`? Ist `/data` im Recovery lesbar?
- Akzeptiert der Bootloader ein vbmeta mit unserem Recovery-Schlüssel? Nimmt das Recovery unser Zertifikat an?
Geht etwas schief: nicht normal neu starten, `RESCUE_K706.md` Route A (Recovery noch ok) oder B.

## Nach dem Update (lesend per ADB)
- Build-Nummer, `getprop`, Plattformsignatur, ob `recovery-from-boot.p` fehlt, Boot-Launcher, Ton, Kamera, Tasten, Bluetooth/WLAN, Fahrzeugeinstellungen (`car.config`, `/great`) erhalten.
- Zweiten Update-Durchlauf mit einem kleinen Test-Paket (Stick) probieren: bleibt unser Recovery erhalten?

## Was an mich zurückgemeldet werden sollte
`build.log`, `verify.json`, `install.log` aus dem Ausgabeordner, das Recovery-Log (`/cache/recovery/last_log`, `last_install`) und was der Bildschirm gezeigt hat.
