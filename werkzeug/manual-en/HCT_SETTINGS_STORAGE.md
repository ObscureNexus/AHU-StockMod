# HCT persistence and state storage

## Proven storage classes

| Class | Examples | Classification |
|---|---|---|
| CarManager `cfg_*` | `cfg_swkey`, `cfg_backlight`, CAN, camera, LED, factory values | persistent OEM/MCU configuration; exact storage location is external |
| CarManager `sta_*` | MCU version, lights, DSP, battery, hardware status | mostly runtime/hardware status |
| CarManager `av_*` | volume, mute, balance, navigation gain, phone state | audio state; partly persistent, partly transient |
| CarManager `rpt_*` | key learning mode, power sequence | transient report/operating mode |
| `Settings.System` | OEM UI values, app selection, screen/window configuration | Android SettingsProvider database |
| System properties | customer, rotation, small window, active package names | boot/vendor or runtime state |

## WheelStudy

WheelStudy does not use its own SharedPreferences file for the mapping. It reads/writes `cfg_swkey=` as a list of 72 values through CarManager. During learning only `rpt_key_mode` is switched.

## Audio

Depending on the operating mode, the current UI value is also read through `Settings.System`; the actual hardware volume goes to CarManager as `av_volume=` or `av_phone_volume=`. So there are at least two state levels that have to be kept in sync.

## Factory/touch data

The update/import code writes structured results to `cfg_factory`, `cfg_factory_ext`, `cfg_user`, `cfg_touch`, `cfg_key`, `cfg_org` and partly `cfg_swkey`. These values can replace extensive device configuration. Always back up the complete original value before changing anything.

## Still unknown

It cannot be determined from the APKs whether `cfg_*` is mirrored in MCU NVRAM, a file under `/data`, a vendor database or several levels. This requires the `CarManager` implementation and filesystem comparisons before/after a harmless change.
