# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Erzeugt user-apps/catalog.tsv (Datei, Name, Paket, Beschreibung, Vorauswahl, SHA-256) aus den APKs; prüft Paketnamen per aapt2.
Danach SHA256SUMS aktualisieren. Aufruf: python3 -I werkzeug/make_catalog.py"""
import subprocess, hashlib, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent; U = R / "user-apps"; AAPT = R / "host-tools/linux-x86/bin/aapt2"
APPS = [  # Datei, Name, erwartetes Paket, Beschreibung
 ("Magisk-31.1.apk", "Magisk", "com.topjohnwu.magisk", "Root-Verwaltung (der Daemon steckt im Boot-Image)."),
 ("FDroid-2.0.3.apk", "F-Droid", "org.fdroid.fdroid", "App-Store für freie Software, hält die Apps aktuell."),
 ("Shizuku-13.6.0.apk", "Shizuku", "moe.shizuku.privileged.api", "Erweiterte Rechte für andere Apps (per Root starten)."),
 ("Twig-1.18.2-full-arm64-v8a.apk", "Twig", "com.twig.app", "Dateimanager mit zwei Fenstern, Netzwerk-Laufwerke."),
 ("Waller-3.3.apk", "Waller", "com.example.waller", "Hintergrundbilder."),
 ("Thorium-138.0.7204.303.apk", "Thorium", "org.chromium.thorium", "Browser (Chromium M138, offizieller letzter Build)."),
 ("AdAway-6.1.4.apk", "AdAway", "org.adaway", "Werbeblocker über die Hosts-Datei (braucht Root)."),
 ("KeyMapper-4.7.0-foss.apk", "Key Mapper", "io.github.sds100.keymapper", "Tasten und Gesten umbelegen."),
 ("Gramophone-1.1.2.apk", "Gramophone", "org.akanework.gramophone", "Musik-Player für lokale Dateien."),
 ("NextPlayer-0.21.0-arm64-v8a.apk", "NextPlayer", "dev.anilbeesetti.nextplayer", "Video-Player."),
 ("FossifyGallery-1.14.2.apk", "Fossify Galerie", "org.fossify.gallery", "Galerie für Fotos und Videos."),
 ("SmartTube-32.80-arm64-v8a.apk", "SmartTube", "org.smarttube.stable", "YouTube-Client ohne Werbung (inoffiziell, Stable 32.80)."),
]
EXTRA = [  # nur per PC-Skript (install_apps.sh), nicht im Image (Platzgrund: Snapshot im Recovery)
 ("Termux-0.118.3.apk", "Termux", "com.termux", "Terminal mit Linux-Paketen; Root über Magisk-su."),
 ("Metrolist-14.0.1.apk", "Metrolist", "com.metrolist.music", "Musik-Client für YouTube Music."),
 ("microg-re-7.3.2-icon-arm64-v8a.apk", "MicroG-RE", "app.revanced.android.gms", "Google-Dienste-Ersatz für gepatchte Apps."),
 ("YT-Music-Morphe_9.30.53_patches-2.2.0.apk", "YT Music (Morphe)", "app.morphe.android.apps.youtube.music", "YouTube Music, gepatcht mit Morphe-Patches 2.2.0 (braucht MicroG-RE)."),
 ("microG-Maps_26.44.06.1006895251.apk", "microG Maps", "org.ungoogled.android.apps.maps.microg", "Karten (Google Maps 26.44.06, gepatcht), braucht MicroG-RE."),
]
lines = ["# Datei\tName\tPaket\tBeschreibung\tVorauswahl\tSHA-256"]
for f, name, pkg, desc in APPS:
    p = U / f
    if not p.is_file(): sys.exit(f"FEHLT {p}")
    out = subprocess.run([str(AAPT), "dump", "badging", str(p)], capture_output=True, text=True).stdout
    m = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'", out)
    if not m or m.group(1) != pkg: sys.exit(f"Paketname passt nicht: {f}: {m and m.group(1)} != {pkg}")
    lines.append("\t".join([f, f"{name} {m.group(3)}", pkg, desc, "1", hashlib.sha256(p.read_bytes()).hexdigest()]))
    print(f"OK {f:40s} {m.group(1)} {m.group(3)}")
(U / "catalog.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(U.glob("*.apk")))
(U / "SHA256SUMS").write_text(sums, encoding="utf-8")
print("catalog.tsv:", len(APPS), "Einträge")
