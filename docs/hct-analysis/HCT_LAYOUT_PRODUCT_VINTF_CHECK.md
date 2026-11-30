# Layout-Produkt – VINTF-Prüfung mit echtem APEX-Inventar

Stand: 23. November 2026, rein offline.

**Ergebnis: `checkvintf` → COMPATIBLE (Exit 0).**

- Framework: gebaute Images von `qcm6125_hctgs_layout` (system, system_ext), Pfad `<work>/AHU-out/qcm6125-hctgs-layout`.
- Vendor: LF2-Stock-Profil (`stock-device-profile/vendor`), Target-FCM-Level 5.
- APEX: 31 Pakete aus `system/apex`, Inventar erzeugt mit `tools/make_apex_info_list.py` (Name und Version aus `apex_manifest.pb`). Das ist kein Laufzeitinventar des Geräts.
- ODM: bewusst leer. Property `ro.product.first_api_level=30`.
- Rohlog: `generated/layout-product-vintf-check.log`.

## Grenzen
- Die Prüfung deckt nur die Manifest-/Matrix-Ebene ab. Kernel-FCM wurde nicht geprüft (kein Kernel-Input).
- Die Laufzeitwirksamkeit der HALs ist nicht nachgewiesen.
- SELinux-Policy-Kompatibilität (plat_sepolicy gegen Vendor-Policy, Mapping 30.0) ist nicht geprüft.
- Die tatsächlich aktivierten APEX-Versionen am Gerät sind unbekannt.
