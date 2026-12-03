# Stock-`CarManager`: Callback- und Handlervertrag

## Quelle und Methode

Untersucht wurde das aus dem LF2-Systemabbild extrahierte
`system/framework/framework.jar`, SHA-256
`7e6ba8eaeb2dac69d09aac4ad89784fb1b39fd964cfab0ff75d2e6218feb3c34`.
Die relevanten Klassen liegen in `classes2.dex`.

Die Analyse verwendet den lokalen, abhängigkeitfreien Read-only-Inspector
`qcm6125-hctgs-research/tools/inspect_dex_code.py`. Er wertet DEX-Class-Data und
Code-Items aus und löst String-, Feld- und Methodenreferenzen symbolisch auf.
Das Firmwareabbild wird dabei nicht verändert.

## Belegte Semantik

| Bereich | Stock-Verhalten |
|---|---|
| `attach(Handler, String)` | nur wenn weder Handler noch Listener gesetzt sind und beide Argumente ungleich `null` sind |
| `attach(CarListener, String)` | gleiche Einmal-Bindungsregel |
| Ereignisfilter | `mType.contains(eventType)`; ausdrücklich kein Gleichheitsvergleich |
| Handler-Nachricht | `Message.obtain(handler, -1)` |
| `Message.obj` | Ereignistyp (`String`) |
| `Message.data` | das vom Callback gelieferte `Bundle` |
| Zustellpriorität | Handler zuerst; Listener nur, wenn kein Handler gesetzt ist |
| `detach()` | Callback abmelden, Handler und Listener leeren; `mType` bleibt erhalten |
| `dispatchMessage(String)` | ruft den Binder mit `Bundle == null` auf |
| fehlgeschlagene Objektabfragen | `String`/Array/Parameter liefern `null`; primitive Abfragen liefern `0`/`false` |
| Callback-Basisklasse | öffentliche `android.microntek.CarManageCallback`, erweitert `ICarManageCallback.Stub`, Standardmethode ist leer |

## Konsequenz für den AOSP-Kompatibilitätslayer

Der bisherige Gleichheitsfilter und das automatische `detach()` vor jedem neuen
`attach()` waren nicht stockkompatibel. Ebenso fehlte `what = -1`. Diese Punkte
sind jetzt korrigiert. Der direkt aufrufbare `putDataChanage`-Pfad ist ebenfalls
geklärt: Ereignis `CarData`, String-Keys `type` und `value`. Normale
`put*State`-Aufrufe schreiben dagegen nur in den Zustands-Bundle und lösen
keinen Callback aus. Noch offen sind die konkreten Bundle-Keys der internen
MCU-Ereignisse.

## Reproduzierbare Abfragen

```sh
python3 tools/inspect_dex_code.py \
  docs/hct-analysis/stock-framework/framework.jar \
  'android.microntek.CarManager$1' --method onStatusChanged

python3 tools/inspect_dex_code.py \
  docs/hct-analysis/stock-framework/framework.jar \
  android.microntek.CarManager --method attach
```
