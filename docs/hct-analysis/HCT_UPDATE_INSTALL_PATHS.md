# HCT-Update-, Installations- und Kopierpfade

Quelle: `HCTManagerService.apk`, `system/bin/hctinstall.sh`, `hctcopy.sh` und `vendor/etc/init/hw/init.hct.rc`.

## Automatische Prüfung von Datenträgern

`MicrontekServer.MediaDetectReceiver` reagiert auf `android.intent.action.MEDIA_MOUNTED`. Der Ablauf ist:

1. externe HCT-/MCU-Konfiguration prüfen;
2. automatische MCU-Aktualisierung prüfen;
3. Touch-Update prüfen;
4. `/hct/apk` auf APKs prüfen;
5. weitere HCT-Konfiguration und Kundenlogo prüfen;
6. erst danach normale Medien-Autowiedergabe behandeln.

### Wichtige Sicherheitsregel

Auf Diagnose- oder Musikdatenträgern keine Dateien mit folgenden Namen im erwarteten Updatepfad ablegen:

- `dmcu.img`
- `gmcu.img`
- `hmcu.img`
- `imcu.img`
- `nmcu.img`

Werden passende Dateien erkannt, startet `HCTManagerService` explizit `com.android.settings.hct.McuUpdate` mit Auto-Update-Extras. Dieser Pfad wird nicht getestet.

## APK-Stapelinstallation

Bei einem Verzeichnis `<Datenträger>/hct/apk` werden alle Dateien mit Endung `.apk` gesammelt und nacheinander installiert. Eine optionale Datei `clear.ext` bewirkt am Ende zusätzlich das Löschen von Launcher-Daten.

Der interne Ablauf:

```text
MEDIA_MOUNTED
-> checkAutoInstallApk(<mount path>)
-> <mount path>/hct/apk/*.apk
-> InstallUtil
-> sys.hct.install.path=<apk>
-> /system/bin/hctinstall.sh
-> pm install -t <apk>
```

`hctinstall.sh` verwendet kein `-r`. Ein vorhandenes Paket lässt sich daher nicht automatisch wie ein normales Replace-Update behandeln. Android prüft außerdem weiterhin Paketname, Signatur und Versionsregeln. Die HCT-Automatik umgeht keine APK-Signaturprüfung.

## Installations-Broadcast

`HCTManagerService.apk` registriert dynamisch:

```text
Action: com.microntek.install.xrross.launcher
Extra:  value=<APK-Pfad>
```

Ist der Pfad vorhanden, wird derselbe `InstallUtil`-Pfad gestartet. Der Receiver wird ohne sichtbare Sender-Permission registriert. Dieser zustandsverändernde Broadcast ist nur dokumentiert und wird nicht als Testbefehl empfohlen.

## Root-/System-Kopierpfad

`hctcopy.sh` liest:

- `sys.hct.copy.path.from`
- `sys.hct.copy.path.dest`
- `sys.hct.copy.file.name`

und kopiert anschließend rekursiv mit `cp -r`; Zieldateien werden teilweise auf `0777` gesetzt. `MicrontekServer.copyFile()` befüllt diese Properties und setzt `service.hctcopy.start=true`.

Dieser Mechanismus besitzt nur geringe Pfadvalidierung. Er ist für die Erklärung von OEM-Importfunktionen relevant, aber kein geeigneter Weg für erste Modifikationen.

## Weitere Init-Hilfsdienste

Die Firmware enthält property-gesteuerte Skripte für Logging, Pre-Copy, externe Mounts, CarPlay und Box-/Reverse-Funktionen. Mehrere laufen als Root mit Shell-SELinux-Kontext. Wegen `androidboot.selinux=permissive` und sehr offenen Geräteberechtigungen ist das System diagnostisch zugänglich, gleichzeitig aber empfindlich gegenüber unkontrollierten Property- oder Broadcast-Aufrufen.

## Konsequenz für unser Vorgehen

Für erste Anpassungen verwenden wir weiterhin:

1. read-only Zustandsabfragen;
2. bekannte, risikoarme Broadcasts;
3. eine normal installierte Steuerungs-App;
4. erst danach – falls erforderlich – kontrollierte System-Image-Anpassungen.

MCU-Auto-Update, generisches Kopieren und versteckte Installationspfade bleiben unangetastet.

