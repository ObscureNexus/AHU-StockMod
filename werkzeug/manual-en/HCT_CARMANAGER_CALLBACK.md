# Stock `CarManager`: callback and handler contract

## Source and method

The subject is the `system/framework/framework.jar` extracted from the LF2 system image, SHA-256
`7e6ba8eaeb2dac69d09aac4ad89784fb1b39fd964cfab0ff75d2e6218feb3c34`.
The relevant classes are in `classes2.dex`.

The analysis uses the local, dependency-free read-only inspector
`qcm6125-hctgs-research/tools/inspect_dex_code.py`. It evaluates DEX class data and
code items and resolves string, field and method references symbolically.
The firmware image is not modified in the process.

## Evidenced semantics

| Area | Stock behavior |
|---|---|
| `attach(Handler, String)` | only if neither handler nor listener is set and both arguments are non-`null` |
| `attach(CarListener, String)` | same one-time binding rule |
| Event filter | `mType.contains(eventType)`; explicitly not an equality comparison |
| Handler message | `Message.obtain(handler, -1)` |
| `Message.obj` | event type (`String`) |
| `Message.data` | the `Bundle` delivered by the callback |
| Delivery priority | handler first; listener only if no handler is set |
| `detach()` | unregister the callback, clear handler and listener; `mType` is kept |
| `dispatchMessage(String)` | calls the binder with `Bundle == null` |
| failed object queries | `String`/array/parameter return `null`; primitive queries return `0`/`false` |
| Callback base class | public `android.microntek.CarManageCallback`, extends `ICarManageCallback.Stub`, default method is empty |

## Consequence for the AOSP compatibility layer

The previous equality filter and the automatic `detach()` before each new
`attach()` were not stock-compatible. `what = -1` was also missing. These points
are now corrected. The directly callable `putDataChanage` path is also
clarified: event `CarData`, string keys `type` and `value`. Normal
`put*State` calls, by contrast, only write into the state bundle and do not trigger
a callback. The concrete bundle keys of the internal
MCU events are still open.

## Reproducible queries

```sh
python3 tools/inspect_dex_code.py \
  docs/hct-analysis/stock-framework/framework.jar \
  'android.microntek.CarManager$1' --method onStatusChanged

python3 tools/inspect_dex_code.py \
  docs/hct-analysis/stock-framework/framework.jar \
  android.microntek.CarManager --method attach
```
