# AOSP-14-GSI: Machbarkeit der Android-Basisfunktionen

Grundlage: Laufzeitdiagnose des IQP94M245P und statische Analyse der LF2-Stock-Images. Diese Bewertung beschreibt ein AOSP-14-GSI über unverändertem Stock-Kernel, DTBO und Vendor. Sie ist keine Bootbestätigung.

| Bereich | Einschätzung nach erfolgreichem Framework-Start | Konkrete Evidenz | Hauptrisiko |
|---|---|---|---|
| Boot | mittel / noch unbewiesen | ARM64, Treble, A/B, Virtual A/B, dynamische Partitionen, VINTF Device Level 5 | AVB, fehlender U-GSI-Schlüssel, separates Android-13-`system_ext`, Datenverschlüsselung und Partitionslayout |
| QLED-Display | hoch | Stock-Kernel/DTBO bleiben; laufender QTI Composer 2.4, Mapper 3.0/4.0, Gralloc/HWC für `trinket` | frühe Panelinitialisierung und Rotation müssen aus Stock unverändert bleiben |
| Touch | hoch | laufendes Eingabegerät `goodix-ts`; Android sieht es als normales Event-Device | Transformation/Rotation, Touch-Konfiguration und früher Bootzustand |
| GPU | hoch | Adreno EGL/GLES, `ro.hardware.egl/vulkan=adreno`, QTI Composer, laufender GPU-Service und Adreno-Firmware | Userspace-/Framework-Kompatibilität und Vulkan-/Gralloc-Versionen |
| WLAN | hoch | laufende Legacy-WLAN-HAL, HIDL-WLAN-Service, `qca_cld3_wlan.ko`, Firmware und aktives `wlan0` | alte HIDL-HAL gegen Android-14-Framework, Hostapd/SELinux und Suspend/Resume |
| normales Android-Audio | mittel bis hoch für HAL; mittel für hörbaren Fahrzeugausgang | Audio HIDL 6.0, `audio.primary.trinket.so`, Qualcomm-Audio-Module und laufender Vendor-Audio-HAL | HCT/MCU muss Quelle, Mute und Verstärkerroute korrekt setzen |
| USB-Host und Massenspeicher | hoch | USB HAL 1.0, DWC3/XHCI, `usbotg`-fstab und laufender Vendor-USB-Service | Mount-/Permission-/SELinux-Unterschiede |
| ADB/MTP/Gadget | mittel bis hoch | ConfigFS und DWC3 vorhanden; aktive OEM-Konfiguration enthält ADB/Diagnosefunktionen | Zielsystem-USB-Property- und Gadget-Konfiguration |
| grundlegende Android-Funktionen | mittel bis hoch | Standard-Qualcomm-HALs, VINTF Level 5, funktionierender Android-13-QSSI-Aufbau | Stock-Product/System-Ext-Pakete können mit Android 14 kollidieren |

## Bootblocker vor dem ersten Test

### AVB/GSI-Schlüssel

`vendor/etc/fstab.default` bindet `system` mit `avb=vbmeta_system` ein und nennt nur:

```text
/avb/q-gsi.avbpubkey
/avb/r-gsi.avbpubkey
/avb/s-gsi.avbpubkey
```

Ein Android-14/U-GSI-Schlüssel ist nicht hinterlegt. Obwohl das Gerät einen entsperrten/orangen Bootzustand meldet, ist `ro.boot.veritymode=enforcing`. Vor einem Test muss deshalb ein verifizierter Weg für deaktivierte Verifikation oder eine konsistente eigene AVB-Signatur vorhanden sein.

### Stock `system_ext` und `product`

Die Partitionen werden separat gemountet. `system_ext` enthält unter anderem HCT SystemUI und HCT Settings aus Android 13. Diese Pakete sind nicht automatisch binär kompatibel mit einem Android-14-Framework und können SystemUI-/Bootschleifen auslösen. Ein sinnvoller AOSP-14-Prototyp benötigt daher eine abgestimmte System-/System-Ext-/Product-Strategie und nicht nur blindes Ersetzen von `system.img`.

### Verschlüsseltes `/data`

`/data` verwendet F2FS mit File- und Metadata-Encryption. Ein fremdes Framework kann vorhandene Schlüssel-/Metadatenpfade anders behandeln. Ein möglicher Datenwipe darf erst nach vollständigem Backup und bewiesenem Restoreweg stattfinden.

## Komponentenbewertung

### QLED-Display

Die kritische QLED-Panelinitialisierung liegt in Stock-Kernel, DTBO und Vendor-Displaystack. Diese Teile würden beim GSI-Versuch nicht ersetzt. Das unterscheidet den Ansatz wesentlich vom inkompatiblen Malaysk-/Dasaita-Komplett-ROM. QTI Composer 2.4, Mapper 3.0/4.0, `gralloc.trinket.so` und `hwcomposer.trinket.so` sind vorhanden.

### Touch

Die Diagnose zeigt `goodix-ts` als funktionierendes Linux-Inputgerät. Sobald der Stock-Kernel es bereitstellt, benötigt AOSP nur den normalen Android-Inputpfad. Offen bleiben Rotationsmatrix, Achsenausrichtung und gegebenenfalls OEM-spezifische Kalibrierung.

### GPU

Der vollständige Adreno-Userspace liegt im Vendor: EGL/GLES-Bibliotheken, Vulkan-/Gralloc-Properties, QTI-Mapper und Adreno-Firmware. Deshalb ist GPU-Beschleunigung mit einem kompatiblen GSI wahrscheinlich. Ein Fallback auf Software-Rendering muss trotzdem als Fehlerzustand geprüft werden.

### WLAN

Kernelmodul, Firmware, Legacy-WLAN-HAL und VINTF-Service sind vorhanden. Basis-WLAN ist deshalb wahrscheinlich. Hotspot, Wi-Fi Direct, Suspend/Wake und Fahrzeugstandby benötigen gesonderte Tests.

### Audio

Der normale Qualcomm-Audio-HAL sollte vom Android-Framework erreichbar sein. Das garantiert jedoch noch keinen Ton an den Fahrzeuglautsprechern: HCTManager/CarService steuern MCU-Kanal, Mute, Verstärker und Quellenwahl. Für einen frühen Test muss entweder der zuletzt aktive Stock-Audiokanal bestehen bleiben oder die minimale HCT-Audiosteuerung portiert werden.

### USB

USB-Host und Massenspeicher hängen überwiegend an Stock-Kernel/Vendor und sind daher wahrscheinlich. ZLink, Android Auto, CarPlay, spezielle Modem-/Diagnosefunktionen und OEM-USB-Umschaltung sind keine grundlegenden USB-Funktionen und müssen separat portiert werden.

## Praktische Erfolgsdefinition für den ersten GSI-Meilenstein

Ein erster erfolgreicher Bring-up verlangt nur:

1. Bootanimation und Launcher ohne Rebootschleife;
2. korrekte native Auflösung, Rotation und Helligkeit;
3. Touch über die gesamte Fläche;
4. bestätigtes Hardware-Rendering;
5. WLAN-Verbindung und Internetzugriff;
6. AudioTrack-Wiedergabe zunächst über USB/Bluetooth und danach über Fahrzeuglautsprecher;
7. USB-Massenspeicher und ADB;
8. mehrere Suspend-/Wake-Zyklen ohne Daten- oder Dateisystemfehler.

MCU, FM-Radio, CAN, Rückfahrkamera, ZLink und OEM-DSP gehören bewusst in spätere Integrationsstufen.

