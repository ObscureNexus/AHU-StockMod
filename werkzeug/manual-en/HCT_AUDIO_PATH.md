# HCT audio path

## Volume

```text
physical/OEM key 273/281
→ MicrontekServer.DoPressKeyTask
→ handler 11/10
→ MTCAdjVolume(1/0)
→ mCurVolume ± 1
→ setVolume
→ av_volume=<scaled value> or av_phone_volume=<value>
→ CarManager → Binder carservice → CarService JNI
→ ioctl on /dev/mtc-car → HCT kernel driver/MCU
→ OEM dialog + VOLUME_CHANGED
```

`VOLUME_SET` is a separate convenience path: `add/sub` normally uses `KEY_VOLMAX/10`, `volume=N` interprets N as a percentage. The default for `KEY_VOLMAX` is 30, but it can be overridden from `cfg_maxvolume=`.

The value actually passed to `CarManager` is scaled by `HctUtil.mtcGetRealVolume()`. Android media volume and MCU volume are therefore not necessarily the same number space.

## Mute

Keycode 258 leads into the mute path. The state is passed to CarManager as `av_mute=true|false` or, in a dockbar variant, to `AudioManager.get/setParameters()`. A volume change with direction 2 synchronizes/updates the state instead of simply computing ±1.

## Audio focus and sources

OEM sources use `av_channel_enter=<source>` and `av_channel_exit=<source>`. Values found are at least `line` and `sys`. The manager logic keeps its own package lists for audio sources, including radio, DVD, music, movie, iPod, AV-In, TV and BT music. This is a proprietary source manager on top of Android's normal `AudioManager`.

Phone states are reported to the MCU separately:

- `av_phone=in|out|answer|hangup`
- `av_phone_sim=…`
- `av_phone_carplay=…`

During phone states the volume display switches to `av_phone_volume=`.

## Navigation and voice prompts

- `av_gps_gain=`: navigation gain
- `av_gps_backvol=`: lowering of the background source
- `av_gps_phone=`: behavior during phone calls
- `av_gps_switch=on|off`
- `av_gps_monitor=on|off`
- `av_gps_autorun=on|off`
- `av_gps_ontop=true|false`
- `av_voiceprompt_package=` and `av_voiceprompt_on=true|false`

`com.microntek.prompt` sets the package and state of the voice prompt. A timeout switches `av_voiceprompt_on` off again after the intended sequence.

## DSP/EQ

`CarService` detects DSP hardware with `sta_dsp=true`, the generation with `sta_dsp_ver=` and a vehicle amplifier with `sta_car_amp=true`. `sta_dsp_ver=v5` extends the internal mode space from 15 to 31.

The actual initialization uses numbered `av_dsp` sub-commands:

| ID | Function evidenced by the settings keys |
|---|---|
| `0` | EQ bands/tone curve |
| `1` | loudness on/off plus loudness gain |
| `2` | bass/bass filter values |
| `3` | `SPA` values; exact DSP designation still open |
| `4` | balance/fader or delay mode of older DSPs |
| `5` | channel level/volume mode |
| `7` | cutoff frequencies |
| `8` | subwoofer settings |
| `10` | custom gain values |
| `11` | automatic delay or manual channel levels of newer DSPs |
| `12` | front/rear/other filter values |
| `13` | combined gain, mute and phase inversion values |
| `14` | auto/manual delay values on newer DSPs |
| `15` | filter frequencies and filter types |
| `16` | surround switch and surround mode |
| `20` | DTS/processing/phantom center and preset values |
| `255` | DSP protocol/generation selection, observed with sub-values `2`, `4`, `5`, `6` |

The mapping is derived from the respective settings constants. The exact byte/register semantics behind the kernel driver remain open.

## Next evidence

For a complete reconstruction, mainly the kernel handler of `/dev/mtc-car`, DSP datasheet formats and runtime values from `dumpsys audio` are missing. Factory gain, delay, filter or DSP values must not be written blindly; wrong values could endanger speakers or the amplifier.
