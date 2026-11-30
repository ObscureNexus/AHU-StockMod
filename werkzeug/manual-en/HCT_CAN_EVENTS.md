# HCT CAN events

## Transport

HCTCanBus primarily reads `/dev/ttyV0` at 38400 baud through Android's hidden `SerialManager`. TPMS customer modules use `/dev/ttyV1`. If the Android serial service is not used, the APK connects to `127.0.0.1:8885`, sends length-prefixed JSON and registers `CanBusData,CanBusAvm`.

## Exported CAN binder

`HCTCanBus.apk` exports `android.microntek.canbus.CanBusServer` with the action `com.microntek.canbusserver`. No component permission is set in the manifest. `onBind()` returns `CanBusServiceInf.Stub`.

Low-risk read operations include:

| Transaction | Method | Result |
|---:|---|---|
| 6 | `getOnOff()` | climate control on/off |
| 8/9 | `getSeatHotLeft/Right()` | seat heating levels |
| 10 | `getWindLoop()` | recirculation status/mode |
| 11–15 | `getWindUp/Mid/Down/FrontMax/Rear()` | air distribution and defrost |
| 16–18 | `getModeAuto`, `getWindLevel`, `getWindLevelMax` | automatic mode and fan level |
| 19/20 | `getTempLeft/Right()` | set temperatures |
| 21–25 | unit, AC, rear lock, AC max, dual | further climate states |
| 26–32 | Fast/Loopa/Normal/Soft and display flags | extended climate states |
| 34 | `getAriFloatViewShow()` | climate overlay status |
| 35 | `getAirConfig()` | climate configuration array |
| 38 | `getCanParameters(String)` | read CarManager parameters |
| 39 | `getCanbusType()` | active CAN decoder type |
| 40 | `getCanbusConfig()` | configuration array |

`getCanbusConfig()` returns at least `[CAN type, vehicle type, front door configuration, rear door configuration, climate configuration]`; the array has 16 positions in total.

Transactions 1, 4, 33, 36 and 37 write or send data. In particular 36 (`sendCanbusData`) writes raw bytes to the CAN transport and must not be called experimentally.

Since this is a bound app service and not a global ServiceManager service, it cannot be reached with a simple `service call`. A later diagnostic app can bind it explicitly and use the read methods exclusively.

## States visible on the Android side

| State | Representation / forwarding |
|---|---|
| Reverse gear | `CarManager` state `backview`; report `type=backview`, boolean |
| Handbrake | state `handbrake`; report `type=handbrake`, boolean |
| Headlights | state `headlight`; report `type=headlight`, boolean; additionally `sta_ill=` / `com.microntek.carlight` |
| Vehicle power | state `carpower`; report `type=power`, boolean |
| general keys | CarManager event `type=key`, int `value` |
| Doors | broadcast contains `doorinfo` as six values for front left/right, rear left/right, hood and trunk; side swap configurable |
| Parking sensor/radar | serializable `Radar`/byte data to exported overlay services |
| Climate | serializable `AirCondition` object to `AirServer` |
| BSD | extras `BSD_LEFT`, `BSD_RIGHT`, `canbustype` to `BsdServer` |
| Warnings | serializable `warningdata` to `WarningServer` |
| TPMS | customer-specific via `/dev/ttyV1` and overlay/app paths |

## Exported overlay services and inputs

| Service | relevant extras |
|---|---|
| `AirServer` | `canbustype`, `airdata` (`Serializable`) |
| `DoorServer` | `doordata` (`Serializable`) |
| `RadarServer` | `canbustype`, `customerSub`, `radardata` (`Serializable`) |
| `ParkServer` | `canbustype`, `park` (byte array/Serializable) |
| `BsdServer` | `canbustype`, `BSD_LEFT`, `BSD_RIGHT` |
| `WarningServer` | `warningdata` (`Serializable`) |

Although these services are exported in the manifest, the proprietary serialized classes cannot sensibly be created with `am startservice`. They are not simple shell APIs.

## Media and phone integration

CanBusServer also processes BT connection status and phone number as well as media metadata/positions (`name`, `artist`, `album`, `all`, `cur`, `time`, `playMode`). This lets instrument-cluster/CAN displays receive radio, music and phone information. This is mostly Android → CAN and not necessarily a state read from the vehicle.

## Variant problem

The APK contains numerous customer/vehicle decoders. The presence of a decoder does not prove that it is active on the IQP94M245P. What matters are `cfg_canbus=`, `cfg_cansub_*`, `canbustype` and the customer class instantiated at runtime. These values have to be read on the device before vehicle-specific byte mappings are reliable.

Evidenced subfields:

| Parameter | Use |
|---|---|
| `cfg_cansub_1=` | vehicle type |
| `cfg_cansub_3=` | CAN key mode |
| `cfg_cansub_6=` | front door configuration |
| `cfg_cansub_7=` | climate configuration |
| `cfg_cansub_8=` | rear door configuration |
| `cfg_cansub_10=` | second vehicle type/subtype |
| `cfg_cansub_11=` | CAN customer variant |
| `cfg_cansub_12=` | temperature unit |

## Practical next test

The five status queries through `com.microntek.request.event` are safer than raw CAN or service injection. After that, lights, handbrake and reverse gear can be changed in a controlled way while logging only the `report.event` replies.
