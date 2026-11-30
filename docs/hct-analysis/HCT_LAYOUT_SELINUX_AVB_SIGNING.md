# Layout-Produkt – SELinux, AVB und Signierung (offline)

Stand: 23. November 2026. Kein Gerätezugriff.

## SELinux
`secilc -m -M true -G -N -c 30` kompiliert die neue Android-14-Plattform-Policy (plat_sepolicy.cil, mapping/30.0 + 30.0.compat, system_ext) zusammen mit `plat_pub_versioned.cil` und `vendor_sepolicy.cil` aus dem LF2-Stock-Vendor erfolgreich (Exit 0, 1.197.587 B). Kontrolle mit der Stock-Plattform: ebenfalls Exit 0 (1.195.246 B). Das ist ein Compile-Nachweis, keine Laufzeitprüfung (Domänen, Dateikontexte, Denials am Gerät offen). Hinweis: `precompiled_sepolicy` im Stock-Vendor passt nicht zum neuen System (sha256-Dateien), init kompiliert beim Boot selbst.

## Schlüssel
- Stock-`vbmeta` (RSA4096, SHA-1 2597c218…) und `vbmeta_system` (RSA2048, SHA-1 cdbb7717…) verwenden die öffentlichen AOSP-AVB-Testschlüssel `testkey_rsa4096.pem` / `testkey_rsa2048.pem` (extern/avb/test/data), per Public-Key-SHA-1 verifiziert.
- Das OTA-Zertifikat (`otacert`, SHA-256 A4:0D:…:F5:DC) ist das AOSP-`testkey.x509.pem`; der passende Schlüssel `testkey.pk8` liegt im Baum.
- Folge: Neue Images und OTA lassen sich mit denselben Schlüsseln signieren wie der Stock. Ob der Bootloader/Recovery sie akzeptiert, bleibt am Gerät zu zeigen, ist aber kein neuer Vertrauensanker.

## AVB-Ergebnis (Staging `<work>/AHU-out/payload-stage`)
- `system`, `system_ext`, `product` mit Hashtree-Footer (sha256, FEC 2 Roots), Partitionsgrößen 1.054.765.056 / 327.897.088 / 299.347.968 B.
- `vbmeta_system.img`: SHA256_RSA2048, Rollback-Index **1659657600 (= Stock, keine Anhebung)**, Location 0, Deskriptoren der drei Images; `avbtool verify_image` erfolgreich.
- Äußeres `vbmeta` bleibt Stock (verkettet nur den Schlüssel von `vbmeta_system`).
