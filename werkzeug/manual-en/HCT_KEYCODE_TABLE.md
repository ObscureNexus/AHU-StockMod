# HCT keycode table

The primary source is `HCTWheelStudy` (`Util.studykeyvaules` and `canstudykeyvaules`). **Confirmed** means that a concrete runtime path was also found in ManagerService/SystemUI. **Symbolic** means: an OEM resource name exists, but the function was not separately proven on this IQP94M245P.

| Decimal | Hex | OEM meaning | Status / note |
|---:|---:|---|---|
| 13 | 0x000D | Backlight on/off | confirmed: `ctl_key=13` |
| 256 | 0x0100 | Mode | confirmed |
| 257 | 0x0101 | Play/Pause | symbolic |
| 258 | 0x0102 | Mute | confirmed |
| 260 | 0x0104 | Up | symbolic |
| 263 | 0x0107 | Left | symbolic |
| 264 | 0x0108 | Enter | symbolic |
| 265 | 0x0109 | Right | symbolic |
| 267 | 0x010B | Stop | symbolic |
| 268 | 0x010C | Down | symbolic |
| 273 | 0x0111 | Volume up | confirmed: exactly +1 |
| 276 | 0x0114 | Seek down | symbolic |
| 277 | 0x0115 | Select/Sound | confirmed |
| 278 | 0x0116 | Seek up | symbolic |
| 281 | 0x0119 | Volume down | confirmed: exactly −1 |
| 283–291 | 0x011B–0x0123 | Digits 1–9 | CAN table, symbolic |
| 292 | 0x0124 | Digit 0 | CAN table, symbolic |
| 293 | 0x0125 | 10+ / 10E | CAN table, symbolic |
| 295 | 0x0127 | Eject | only with DVD configuration |
| 296 | 0x0128 | DVD | confirmed, only with DVD configuration |
| 297 | 0x0129 | Radio | confirmed |
| 298 | 0x012A | Loudness | confirmed |
| 299 | 0x012B | Previous track | symbolic |
| 300 | 0x012C | Next track | symbolic |
| 301 | 0x012D | Tune up / Fast back | depends on CAN context |
| 302 | 0x012E | Tune down / Fast forward | depends on CAN context |
| 303 | 0x012F | EQ | confirmed |
| 304 | 0x0130 | Bluetooth | confirmed |
| 305 | 0x0131 | Navigation | confirmed |
| 306 | 0x0132 | APS | symbolic |
| 308 | 0x0134 | Back | confirmed: Android Back |
| 309 | 0x0135 | Menu | confirmed |
| 310 | 0x0136 | Home | confirmed; minimizes the foreground app |
| 311 | 0x0137 | Tune down | symbolic |
| 312 | 0x0138 | Tune up | symbolic |
| 316 | 0x013C | Answer | confirmed: Bluetooth path |
| 317 | 0x013D | Hang up | symbolic |
| 319 | 0x013F | AV-In/AUX | confirmed |
| 320 | 0x0140 | TV | confirmed, only with TV configuration |
| 321 | 0x0141 | Settings | confirmed |
| 327 | 0x0147 | Answer/Hang up | confirmed: Bluetooth path |
| 331 | 0x014B | Music | confirmed |
| 332 | 0x014C | Display/Brightness | confirmed: brightness cycle |
| 333 | 0x014D | Front camera/360 | confirmed |
| 335 | 0x014F | TA | CAN table, symbolic |
| 337 | 0x0151 | iPod | confirmed |
| 338 | 0x0152 | AMS | symbolic |
| 342 | 0x0156 | AVM | CAN table, symbolic |
| 344 | 0x0158 | Voice | CAN variant |
| 345 | 0x0159 | NX | CAN table, meaning open |
| 346 | 0x015A | NS | CAN table, meaning open |
| 349 | 0x015D | Band | symbolic |
| 359 | 0x0167 | Clock | confirmed |
| 365 | 0x016D | Recent | confirmed: sends the Recent path |
| 384 | 0x0180 | Voice | confirmed |
| 519 | 0x0207 | Screen Clock | confirmed; no hard display off |
| 768–771 | 0x0300–0x0303 | combined CAN keys | symbolic; resource names depend on context |
| 782 | 0x030E | Next/Answer | symbolic |
| 783 | 0x030F | Previous/Hang up | symbolic |
| 784 | 0x0310 | combined CAN key | symbolic |
| 787 | 0x0313 | ZLink | confirmed |
| 791 | 0x0317 | Amazon/Alexa | confirmed |
| 792 | 0x0318 | Asuka AVM | confirmed |
| 793 | 0x0319 | Asuka TPMS | confirmed |
| 794 | 0x031A | Climate control | symbolic |
| 795 | 0x031B | Vehicle info | symbolic |
| 796 | 0x031C | Vehicle settings | symbolic |
| 800 | 0x0320 | Rotate | confirmed |
| 802 | 0x0322 | Android Auto | confirmed |
| 803 | 0x0323 | CarLife | confirmed |
| 804 | 0x0324 | DLNA | confirmed |
| 805 | 0x0325 | HiCar | confirmed |
| 806 | 0x0326 | Mirror | confirmed |
| 2048 | 0x0800 | Power | WheelStudy symbol only; effect not shown here |

## Further ManagerService keycodes

These appear in the runtime switch, but not necessarily in the normal WheelStudy selection:

| Code | Function |
|---:|---|
| 336 | Movie |
| 339 | Screenshot |
| 353 | Radio variant |
| 360 | Front/360 variant |
| 362 | Sync |
| 514 / 515 | View/Camera |
| 516 | SoundExpress |
| 517 | Touch key learning |
| 520 / 521 | Radio variants |
| 786 | EasyConnect |
| 788 | Bluetooth music |
| 1160 | Recent variant |
| 1163 | Media |

## Persistence format

`cfg_swkey` always consists of 72 decimal values:

```text
raw0,short0,long0,raw1,short1,long1,...,raw23,short23,long23
```

Zero means unassigned. In CAN mode the first triple is `0,1,<canbustype>` and the learned keys start at the second triple. Back up the complete original string before any change.
