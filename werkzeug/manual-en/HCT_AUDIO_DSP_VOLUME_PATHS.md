# Audio, DSP and volume in the HCT stock (analyzed offline) and reimplementation status

As of 23 November 2026. Source: LF2 images (`services.jar`, `libandroid_servers.so`, `HCTManagerService.apk`, `LFAmpSetup.apk`, `HCTSystemUIMsm13.apk`, vendor audio HAL), read with the project's dex/ELF tools. Nothing checked on the device.

## Key statement
The Qualcomm audio (DSP firmware, `/vendor/lib/rfsa/adsp`, ACDB, audio HAL) is part of the vendor side and unchanged. **The vehicle audio control (amplifier, EQ, loudness, DTS, filters, delay, balance, volume to the MCU), however, lives entirely in the stock framework (`CarService` in `services.jar`) and in `HCTManagerService`. Neither is contained in the new Android 14 build.** The vendor audio HAL knows no MCU commands (no `mtc`/`/dev` strings in `audio.primary.trinket.so`).

## The chain (stock)
```
MCU hardware keys ──serial frame format──► /dev/ttyV2 ──► CarService.DataProc/cmdProc
      (start 0xFA, 2-byte length, cmd1/cmd2)              ├─ SystemKey(): KeyEvent via InputManager.injectInputEvent
                                                          └─ dispatchCallback(): status/events to apps (CarPower, CarApp, CanBus, Dvd, Dab,
                                                             Radio freq/pi/tp/seek, TouchStudy, dsp_spk_vol, dsp_spk_delay, …)

Android volume (AudioService) ─ VOLUME_CHANGED_ACTION / com.microntek.VOLUME_SET
      └► HCTManagerService (MicrontekServer): stores Settings.System av_volume=, av_phone_volume=, av_default_volume=
              └► CarManager.setParameters("av_volume=N") ─► Binder "carservice" ─► CarService.native_setParameters
                      └► JNI: open("/dev/mtc-car"); ioctl(fd, strlen(s), s)   ──► kernel driver ──► MCU/amplifier
Queries: ioctl(fd, strlen(q) | 0x10000, buf[3072]) → answer string in buf

At startup: CarService.initDsp/initEQ/initHctDspInfo read sta_dsp_ver=, sta_dsp=, sta_car_amp=, ro.product.dspversion/dspconfig
and push stored EQ/filter/delay values (settings: KeyCTmode, KeyCustomEQ…, KeyLudGain, filter/delay/gain strings) to the MCU via av_eq=, av_dsp=, av_lud=, av_balance=, av_sub=, av_car_eq_balance=.
EQ/amplifier UI: `LFAmpSetup` (com.microntek.ampsetup) and `com.microntek.caramp` (if active).
```
The protocol to the kernel driver is trivial (`key=value` strings, ioctl request = length). The effort lies in the receive path (`/dev/ttyV2`) and in `HCTManagerService`.

## Command vocabulary (source of the strings)
- Volume/audio: `av_volume=`, `av_mute=`, `av_phone_volume=`, `av_default_volume=`, `av_channel[_enter|_exit]=`, `ctl_backview_vol=`, `cfg_maxvolume=`, `cfg_vol_max_default=`
- Navigation mixing: `av_gps_gain=`, `av_gps_backvol=`, `av_gps_switch=`, `av_gps_monitor=`, `av_gps_phone=` (plus `av_gps_package/autorun/ontop`, `av_voiceprompt_package`: app control)
- DSP/EQ: `av_eq=`, `av_lud=`, `av_dsp=`, `av_balance=`, `av_sub=`, `av_car_eq_balance=`, `cfg_password_dsp=`, status `sta_dsp=`, `sta_dsp_ver=`, `sta_car_amp=`
- Not audio (deliberately excluded): `ctl_key=` (MCU key emulation, e.g. 13/295/332 in SystemUI), `ctl_tmode=`, `cfg_*` (persistent MCU configuration), `rpt_*`.

## Reimplementation status (code only, NO build, NO device test)
Implemented in `qcm6125-hctgs-research/car-integration/hct-compat/` (milestone 2, OFF by default):
1. `ParameterPolicy.AUDIO_WRITE`: allowlist of exact audio/DSP keys with strict value shapes (integer, true/false, on/off, integer CSV, max. 160 characters). `ctl_*`, `cfg_*`, app/package keys and injection attempts stay blocked.
2. `service/jni/mtc_car_jni.c` + `MtcCarParameterBackend`: bridge to `/dev/mtc-car` exactly following the stock protocol; checks the allowlist a second time.
3. `HctCarService` only forwards `AUDIO_WRITE`, and only if the runtime gate is open (`persist.librehu.hct.audio_write=true`) **and** `ro.librehu.hct.backend=mtc`. The default stays `unavailable`/`replay` without write access.
4. Tests: policy assertions, gate host test (`HctCarServiceHostTestMain`), compile of all sources against Android stubs (`-Werror`), C syntax check. All 105 project tests green. Not checked: real Soong compilation, JNI loading, device.

## NOT yet reimplemented (needed for volume/keys/DSP to really work)
| Component | Content | Effort/risk |
|---|---|---|
| Receive path `/dev/ttyV2` | parse frames (`HctUtil.getFramePos`), `cmdProc` (~1000 bytecode lines, dozens of commands), hardware keys via `injectInputEvent`, status callbacks | high; without it no steering-wheel/MCU keys, no MCU events |
| `config_serialPorts` | overlay `/dev/ttyV2` for `SerialManager`; check permissions/label of `/dev/ttyV2` and `/dev/mtc-car` on the device (no rules found in the image) | low, but only verifiable on the device |
| `HCTManagerService` | volume/power/source manager (`android.microntek.service`, uid system). Portable as a newly signed platform app; uses Android 13 hidden APIs → runtime risk under 14 | medium–high |
| `LFAmpSetup` (+ possibly `caramp`) | EQ/amplifier UI, needs `sta_dsp*` and `av_*` paths | medium |
| SystemUI volume | the nav bar sends `VOLUME_UP/DOWN` (AOSP volume) → `VOLUME_CHANGED_ACTION` → HCTManagerService → `av_volume=`; no `ctl_key` | low, once HCTManagerService runs |

**Decision open (strategy for the receive path and HCTManagerService):**
A. *Port the OEM code:* extract stock `CarService`/`HctUtil` from `services.jar` with R8 and package them with the JNI shim into a platform app; re-sign `HCTManagerService.apk`. Fast, preserves all device-variant quirks; proprietary OEM code, local use only.
B. *Clean room:* implement only the needed commands ourselves. Cleaner, but slow and error-prone (device variants `HZC25/HZC27`, `customer.sub`).
Recommendation: A for the receive path, then step-by-step hardware tests with the gate closed.
