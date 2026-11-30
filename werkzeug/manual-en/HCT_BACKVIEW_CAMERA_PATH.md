# Rear-view, front-view and right-view camera path

## Primary event source

The central state originates in `com.android.server.microntek.CarService`. The service reads `/dev/ttyV2` at 38400 baud. In protocol group 22 the following apply:

| Subcode | Meaning |
|---:|---|
| 67 | camera view active |
| 68 | camera view ended |

With subcode 67, a further data byte determines the mode:

| Value | `backview_mode` |
|---:|---|
| 1 | `backview` |
| 6 | `frontview` |
| 7 | `rightview` |
| other | no named mode |

Regardless of the mode, the boolean state `backview=true` is set. Technically, this state therefore means "prioritized vehicle camera active" rather than strictly "reverse gear engaged".

## Android distribution

```text
MCU/CarService event
-> CarManager state backview + optional backview_mode
-> callback CarEvent(type=backview, value=true/false)
-> HCTManagerService.UpdataBackView()
-> broadcast com.microntek.report.event
   type=backview, value=<boolean>
-> start/end of the OEM camera view
```

When the camera view ends, `HCTManagerService` restores a previously suspended navigation or app if necessary. The camera path therefore takes priority over normal app launches.

## CAN link

`HCTCanBus.apk` reads the shared `CarManager` state `backview`. While it is active, radar/parking information is displayed preferentially. Vehicle decoders can additionally send a steering angle with the broadcast `com.microntek.canbusbackview` and extras `canbustype` and `lfribackview`.

The CAN steering angle does not trigger the central backview state itself; it supplements the already active camera/parking view.

## Video signal

CarService reports `type=video_signal` separately and distinguishes channels such as `backview`, `avin` and `tv`. Camera trigger and an existing video signal are therefore two separate states. This explains possible cases of a black camera view despite a detected reverse gear.

## Safe observation

```sh
am broadcast -a com.microntek.request.event --es type backview
logcat -v threadtime | grep -E 'backview|frontview|rightview|video_signal|CarEvent|CarPower'
```

Only observe and engage reverse gear on the vehicle normally. Do not send raw data to CAN, `/dev/ttyV2` or the exported CAN binder.
