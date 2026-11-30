# LF2-abgeleiteter OTA-Kandidat (offline, NICHT geräteabgenommen)

Stand: 23. November 2026. Kein Gerätezugriff, nichts geflasht.

## Artefakte
- Dauerhaft: `/mnt/backup/AHU/artifacts/lf2-layout-ota-candidate-20261123/` (`ota-layout-candidate.zip` 820.813.672 B, SHA-256 `93a44d48616d67ea6223ecd6470b67a304a1166828b56e8610ed784870716dd6`, `payload_properties.txt`, `vbmeta_system.img`, Verifikationsbericht).
- Arbeitsstand: `<work>/AHU-out/payload-stage/` (Images mit AVB-Footer, `payload.bin`, ZIP).

## Aufbau
**Voll-Payload** im Format des LF2-Stocks (CrAU v2, Minor 0, 13 Partitionen, `dynamic_partition_metadata` und Gruppe `qti_dynamic_partitions` unverändert). Ersetzt: `system`, `system_ext`, `product` (Android 14 Layout-Build mit Hashtree-Footer) und `vbmeta_system` (neu, mit Stock-Schlüssel RSA2048, Rollback-Index unverändert 1659657600). Alle anderen Partitionen (vendor, boot, recovery, dtbo, vbmeta, devcfg, rpm, tz, xbl) werden byteidentisch aus dem Stock-Payload übernommen. Das umgeht die Abhängigkeit von Partial-Update/Snapshot-Fähigkeit und `delta_generator`.
`max_timestamp`/`post-timestamp` = 1795391679 (neuer als Stock 1784274352, kein Downgrade). `care_map.pb` für die drei neuen Partitionen neu berechnet (Stock-Vendor-Eintrag übernommen).
Werkzeuge: `qcm6125-hctgs-research/tools/build_lf2_derived_payload.py`, `build_ota_zip.py`, `verify_derived_payload.py`, `make_apex_info_list.py`.

## Offline bewiesen (`generated/derived-payload-verification.json`)
- Metadaten- und Payload-Signatur (RSA/SHA-256, AOSP-`testkey`, gleiche Methode reproduziert die Stock-Metadatensignatur) gültig.
- Alle Blob-Offsets sequenziell, alle Operations-SHA-256 korrekt, Header/Properties konsistent.
- Alle 13 Partitionen lassen sich aus den Operationen rekonstruieren und stimmen mit dem Manifest-Hash und den Zielimages überein.
- ZIP: alle `ota-property-files`-Offsets zeigen auf die exakten Bytes.
- `avbtool verify_image` für die drei Images und `vbmeta_system`; `checkvintf` COMPATIBLE; SELinux-Policy kompiliert gegen Stock-Vendor; Kernel 4.14.190 ≥ Mindest-LTS 4.14.180 (Quellprüfung).

## NICHT bewiesen / Risiken
1. **Geräteakzeptanz:** Handgebauter Payload; ob die LF2-`update_engine` ihn annimmt, ist nur am Gerät zu zeigen. Das ZIP ist nicht außen signiert (nur für Recovery/Sideload relevant, nicht für `update_engine`).
2. **Boot/Laufzeit:** Android 14 auf Android-11-Vendor/Kernel (VINTF-Level 5): Boot, QLED/Touch, WLAN, USB, Audio, HAL-Verhalten, SELinux-Denials sind ungeprüft. Der `precompiled_sepolicy` des Stock-Vendors passt nicht, `init` muss zur Bootzeit kompilieren.
3. **Rückweg:** Der Stock-Payload bleibt als Rückfall-OTA nutzbar, nur wenn der Slot-Wechsel/Rollback am Gerät funktioniert; vollständige Sicherung und read-only Live-Prüfung (Slots, `lpdump`, Snapshots) stehen aus.
4. `userdebug`/`test-keys`, kein Magisk, keine eigenen Apps, kein Split-Screen-Nachweis.
5. Einmaliges Risiko: `post-sdk-level=34`/Fingerprint wechseln; Apps oder Dienste, die den Stock-Fingerprint prüfen, können sich anders verhalten.
