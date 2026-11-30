# CarManager parameter lexicon

The firmware analysis proves the complete transport chain: `CarManager` -> binder `carservice` -> `CarService` -> JNI -> `/dev/mtc-car`. The meanings come from concrete call sites in `HCTManagerService.apk`, `framework.jar` and `services.jar`. Prefixes are consistent: `cfg_` configuration, `sta_` status query, `ctl_` immediate control command, `av_` audio/video and `rpt_` report/operating mode.

159 distinct literal parameter forms were found in the currently decompiled firmware parts. Dynamically composed values come on top of that.

## Configuration (`cfg_`)

| Parameter | Use / meaning |
|---|---|
| `cfg_swkey=` | 72 values for 24 steering-wheel key triples |
| `cfg_key=` | general key/panel configuration |
| `cfg_touch=` | touch configuration/calibration |
| `cfg_backlight=` | brightness level; read and written |
| `cfg_brightness_max=` | configured brightness maximum |
| `cfg_maxvolume=` | OEM maximum volume |
| `cfg_vol_max_default=` | default upper limit |
| `cfg_acc_delay=` | ACC delay mode |
| `cfg_right_view=` | right camera / right-view mode |
| `cfg_nightmode=` | night mode; the value 20 is set in a headlight branch |
| `cfg_backscreenmode=` | rear/second screen mode |
| `cfg_rear_camera=` | rear-view camera configuration |
| `cfg_frontview=` | front camera configuration |
| `cfg_360_dis=` | 360° display enabled |
| `cfg_canbus=`, `cfg_cansub_0…12=` | CAN type and sub-configurations |
| `cfg_wheelstudy_type=` | type of the steering-wheel key learning function |
| `cfg_advchip=` | `0` means no CVBS/advanced chip; other values set `cvbs_available=true` |
| `cfg_radio=` | the value `1` disables the normal HCT radio app; other values enable it |
| `cfg_dvr=` | `0` USB/standard DVR, `1` CVBS DVR, `2` both, other values both off |
| `cfg_dab=` | DAB variant; `2` normal DAB app, `3` YHS serial instead of YHS USB |
| `cfg_rear_panel=` | enables the rear panel app on older Android versions |
| `cfg_carbox_hdmi=` | the value `1` enables the HDMI/cursor switch path |
| `cfg_dvd=`, `cfg_dtv=`, `cfg_ipod=`, `cfg_bt=`, `cfg_tpms=` | present/enabled hardware modules |
| `cfg_led=`, `cfg_led_type=`, `cfg_led_multi=` | key/panel lighting |
| `cfg_beep=` | key tone configuration |
| `cfg_mirror=` | mirroring option |
| `cfg_powerdelay=` | power/shutdown delay |
| `cfg_factory=`, `cfg_factory_ext=`, `cfg_factory_part=…` | factory data or partial queries |
| `cfg_user=`, `cfg_org=` | user/original configuration |
| `cfg_password=`, `cfg_password2=`, `cfg_password_ext=…` | factory password data; sensitive |

## Status (`sta_`)

| Parameter | Meaning |
|---|---|
| `sta_mcu_version=`, `sta_mcu_ver=`, `sta_mcu_versub=`, `sta_mcu_date=`, `sta_mcu_time=` | MCU identity and time |
| `sta_mcu_type=`, `sta_mcu_o=` | MCU/original panel type |
| `sta_mcu_type=` | additionally exactly: `1` = MCU-G path, `5` = MCU-J path |
| `sta_mcu_o=` | `yes` marks an original panel |
| `sta_ill=` | the string `true` is taken into the CarService state as headlight/light on |
| `sta_driving=` | the string `true` is published as `handbrake=true`; the OEM naming is misleading |
| `sta_orientation=` | `0`, `1` or `2`; published as the orientation state |
| `sta_aux=` | the string `true` is published as AUX available/active |
| `sta_car=` | comma-separated answer; first field: `0=acc_off`, `1=power_off`, `2=power_on` |
| `sta_sleep_enable=` | `false` prevents the HCT sleep path in the PowerManager; the default assumption is `true` |
| `sta_power=` | power status |
| `sta_360=` | `true` or `2` means 360° hardware present; `2` marks the HZC variant |
| `sta_dsp=`, `sta_audio_chip=`, `sta_radio_chip=` | audio/DSP/radio type |
| `sta_dsp_ver=` | DSP generation; `v5` enables 31 instead of 15 DSP modes |
| `sta_dvd=`, `sta_ipod=`, `sta_mfi=` | media hardware status |
| `sta_touch_info=`, `sta_touch=`, `sta_panel_ctl=` | touch/panel information |
| `sta_bat_info=` | battery information |
| `sta_car_amp=` | vehicle amplifier status |
| `sta_video_signal=`, `sta_cvbs_out=`, `sta_cvbs_setting=` | video/CVBS status |
| `sta_function=N` | numbered feature flags; semantics differ per call site |

### Evidenced `sta_function` numbers

| Query | Evidenced use |
|---|---|
| `sta_function=18` | value `1` enables screen clock/screensaver support |
| `sta_function=24` | default value for GPS/phone mix volume |
| `sta_function=30` | value `1` enables the HDMI app |
| `sta_function=41` | value greater than `0` enables LED settings |
| `sta_function=44` | XLY1-specific initialization of volume, EQ, balance, rear volume and GPS gain |

### Evidenced factory subfields

| Query | Use |
|---|---|
| `cfg_factory_part=100,1` | CarPlay type/CarPlay activation |
| `cfg_factory_part=104,1` | value `1` disables the AV-IN app |
| `cfg_factory_ext_part=0,1` | HiCar |
| `cfg_factory_ext_part=1,1` | EasyConnection |
| `cfg_factory_ext_part=5,1` | mirroring/CPAA-related option |
| `cfg_factory_ext_part=6,1` | DLNA |
| `cfg_factory_ext_part=18,1` | fan app |
| `cfg_factory_ext_part=19,1` | Android Auto |
| `cfg_factory_ext_part=20,1` | CarLife |

The remaining subfields `4`, `98` and others are evidenced, but their semantics are not yet clear enough from the respective call site.

## Control (`ctl_`)

| Parameter | Effect / risk |
|---|---|
| `ctl_key=<code>` | forwards an OEM key to hardware/framework; known values include 13, 257, 295, 332, 342, 800 |
| `ctl_beep=1` | trigger a beep |
| `ctl_backview_vol=` | volume during the reverse camera |
| `ctl_acc_det=on|off` | toggle ACC detection; high risk |
| `ctl_reset=0` | reset/reboot path; do not test |
| `ctl_tmode=` | test/touch mode; do not change without knowing the protocol |
| `ctl_lcd=` | LCD control; meaning open |
| `ctl_canbus_list=`, `ctl_canbus_menu_list=` | CAN menu/list selection |
| `ctl_dtv_list=`, `ctl_dab_list=` | media list control |

## Audio/video (`av_`)

| Parameter | Meaning |
|---|---|
| `av_volume=` | normal OEM volume, scaled internally |
| `av_phone_volume=` | phone volume |
| `av_default_volume=` | start/default volume |
| `av_mute=true|false` | mute state |
| `av_balance=` | balance/fader data |
| `av_eq=` | EQ data |
| `av_sub=` | subwoofer data |
| `av_lud…` | loudness |
| `av_gain=` | audio gain |
| `av_channel_enter=`, `av_channel_exit=` | enter/leave source focus |
| `av_gps_gain=`, `av_gps_backvol=`, `av_gps_phone=` | navigation mix/gain/phone interaction |
| `av_gps_switch=`, `av_gps_monitor=`, `av_gps_autorun=`, `av_gps_ontop=` | navigation control |
| `av_voiceprompt_package=`, `av_voiceprompt_on=` | voice prompt routing |
| `av_phone=`, `av_phone_sim=`, `av_phone_carplay=` | phone states: `in`, `out`, `answer`, `hangup` |

## Report modes (`rpt_`)

| Parameter | Meaning |
|---|---|
| `rpt_key_mode=normal|key|swkey|cankey|touch` | kind of key/learning events |
| `rpt_power=true|false|wait` | power reporting or power sequence |
| `rpt_touch_win=` | touch window reporting |
| `rpt_media_safemounted=start|end` | marker around the storage mount query |
| `rpt_service_ready=true` | `CarService` reports completed initialization to the driver |
| `rpt_boot_complete=true` | reported to the driver after Android `BOOT_COMPLETED` |
| `rpt_boot_dexopt=` | reports dexopt/boot progress from the PackageManager |
| `rpt_time=` | time transfer, especially for MCU-J |

## Low-risk read-only queries

For practical validation, initially only the following are suitable:

```text
sta_mcu_version=
sta_mcu_ver=
sta_mcu_type=
sta_mcu_o=
sta_dsp=
sta_dsp_ver=
sta_car_amp=
sta_360=
sta_driving=
sta_ill=
sta_orientation=
sta_aux=
sta_car=
sta_sleep_enable=
cfg_advchip=
cfg_maxvolume=
cfg_vol_max_default=
cfg_backlight=
```

Read queries also go through an `ioctl`, but according to the firmware they are clearly separated from the write path by the set bit `0x10000`.

## Security finding

A receiver path passes a string extra `parameter` directly to `CarManager.setParameters()`. Even with the framework implementation now known, this path is too powerful for tests: it could reach arbitrary `ctl_`, `cfg_` or update parameters. It is therefore deliberately not documented as a shell command.
