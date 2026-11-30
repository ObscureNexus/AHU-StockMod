# HCT power and display path

## Separate states

| State | Evidenced mechanism |
|---|---|
| Brightness change | key 332 → `IRsetBrightness()` → `cfg_backlight=` → display routine |
| Backlight on/off | key 13 → `ctl_key=13` |
| OEM lock screen | SystemUI can use `PowerManager.goToSleep()` plus `lockNow()` |
| Screen clock/screensaver | key 519 or `com.microntek.screensaver`; separate app/logic |
| Vehicle power | `CarManager` state `carpower`, report type `power`, `rpt_power=` sequence |
| ACC delay | `cfg_acc_delay=` / `cfg_powerdelay=` |
| complete reset | `ctl_reset=0`; do not test |

These states are not equivalent. In particular, key 13 is proven as backlight control, not as a complete Android/MCU sleep.

## Brightness

The brightness cycle uses the levels 10, 51, 102, 153, 204 and 255, stores them as `cfg_backlight` and sends `SHOW_BRIGHTNESS_DIALOG`. `BLIGHT_SET` takes `level`, limits the value internally to 0…255 and calls the HCT backlight routine directly.

The headlight state arrives as the boolean `CarManager` state `headlight`. `UpdataHeadLight()` publishes `com.microntek.report.event` (`type=headlight`, `value` boolean). In addition, `com.microntek.biglight.state` reads the parameter `sta_ill=` and publishes `com.microntek.carlight` with `state`.

## Vehicle power/ACC

ManagerService initializes itself from `mCarManager.getStringState("carpower")`. State changes are processed as `power` and reported through `com.microntek.report.event`. Some customer branches use `rpt_power=true`, `wait` and `false` in sequence; this is an MCU protocol state and not a safe manual switch.

The states and published integer values are now proven exactly:

| CarPower state | internal value | Consequence |
|---|---:|---|
| `power_on` | `2` | power-on routine, `rpt_power=true`, screen-on broadcast, restore of Wi-Fi/AP |
| `power_off` | `1` | power-off routine |
| `acc_off` | `0` | power-off routine and saving/switching off Wi-Fi/AP |
| `sleep` | `-1` | screen-off broadcast, unmount/sleep routine |

These events come in the `/dev/ttyV2` protocol from CarService group 22 with subcodes 64 (`power_on`), 65 (`power_off`), 66 (`sleep`) and 73 (`acc_off`).

`ctl_acc_det=on|off`, `cfg_acc_delay=` and `cfg_powerdelay=` exist, but their exact effect depends on the MCU protocol. They should not be changed experimentally.

## Boot/wake

`ManageService` is started at boot and starts the manager and CAN services. ManagerService holds states for the reverse camera, phone and screen lock and restores the power/screen state after they end. This suggests OEM orchestration rather than pure Android Doze.

## Open points

- whether ACC turns off freezes apps, terminates them or puts the SoC to sleep
- MCU commands behind `rpt_power` and `ctl_key=13`
- wake sources and time until deep sleep

These points require an ACC cycle with logcat, `dumpsys power`, process list and property snapshot; they cannot be resolved reliably statically.
