# chunmi.cooker.r2 – MIoT properties and actions and their support

This document lists the known properties and actions of the cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/chunmi/cooker/r2.py`. The protocol is shared with the
[chunmi.cooker.r401](../chunmi.cooker.r401/miot.md) and the [chunmi.cooker.zwz02](../chunmi.cooker.zwz02/miot.md),
located at `devices/chunmi/cooker/miot_custom.py` and based on the `MiotDevice` of python-miio.

**Nothing was verified at a real `chunmi.cooker.r2` yet.** The commands and responses are the expected ones, the
examples weren't recorded at a device. Please add the responses of a real device to
[#66](https://github.com/syssi/xiaomi_cooker/issues/66).

The cooker uses the MIoT protocol. The commands of the other cookers (`get_prop`, `set_start`, …) don't exist. There are
`get_properties`, `set_properties` and `action` instead, which address a property by `siid` and `piid` and an action by
`siid` and `aiid`. The numbers are part of the
[public specification](https://home.miot-spec.com/spec/chunmi.cooker.r2).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Action | Name | Purpose | Support |
|---|---|---|---|
| 4.1 | `set-start` | Start a cooking profile | ✔ |
| 4.2 | `cancel-cooking` | Stop cooking | ✔ |
| 4.3 | `set-menu` | Store a recipe at the cooker | ✘ |
| 4.4 | `set-factory-reset` | Factory reset | ⊘ dangerous |
| 4.5 | `set-push` | Notification of the vendor | ⊘ |
| 4.6 | `get-temp-history` | Temperatures of the current cooking process | ✔ |
| 4.7 | `set-show-led` | Display setting | ✔ |
| 2.1, 2.2 | `start-cook`, `cancel-cooking` | Start a built-in program and stop | ⊘ 4.1 and 4.2 are used |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration and temperature | ✔ | |
| Show the stage | ◐ | While cooking fine rice and quick rice only |
| Start and stop a program | ✔ | The cooker must be idle |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Own recipes | ✔ | Profiles of 176 bytes |
| Show the reason of a failure | ✔ | Sensor error |
| Keep the display switched on | ✔ | Switch display always on |
| Select the type of rice | ✘ | |
| Change the recipe which is stored at the cooker | ✘ | |

## Reading

### `get_properties` ◐

```
→ get_properties [{"did": "status", "siid": 4, "piid": 17}, …]
← [{"did": "status", "siid": 4, "piid": 17, "code": 0, "value": 1}, …]
```

All properties are requested at once and assigned by `siid` and `piid`. A property is skipped if its `code` isn't `0`.

| Property | Name | Meaning | Support |
|---|---|---|---|
| 4.17 | `status` | Operation mode, see below | ✔ sensor mode |
| 4.18 | `phase` | Number of the cooking phase, unknown meaning | ✘ see `get-temp-history` |
| 4.19 | `menu` | Text. The last 8 characters are the recipe id (hexadecimal) | ✔ sensor program |
| 4.20 | `t-cook` | Cooking duration in minutes | ✔ sensor duration |
| 4.21 | `t-left` | Seconds until the meal is ready. The elapsed ones if the program is keep warm, instant noodles (recipe id 8) or oden | ✔ sensor remaining |
| 4.22 | `t-pre` | Seconds until the meal is ready if the start is delayed | ✔ sensor remaining |
| 4.23 | `t-kw` | Duration of keeping warm | ✘ |
| 4.24 | `taste` | `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| 4.26 | `rice` | Rice id | ✔ sensor rice id |
| 4.27 | `akw` | Auto keep warm. `1`: enabled, `2`: disabled | ✘ |
| 4.28 | `version` | Version | ✘ |
| 4.29 | `e-code` | Error number, `0` if there is none. See below | ✔ sensor error |
| 4.30 | `temp` | Temperature in °C | ✔ sensor temperature |
| 4.31 | `push` | Notification of the vendor | ⊘ |
| 4.33 | `boil` | `1`: the water is boiling | ✘ |
| 4.34 | `show-led` | Display setting, see below | ✔ switch display always on |
| 2.1, 2.2, 2.3 | `status`, `fault`, `auto-keep-warm` | Same information | ⊘ see 4.17, 4.29 and 4.27 |

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `6` | Somebody uses the buttons of the cooker | ✔ `adjusting`, handled as idle but can't be started |

| `e-code` | Meaning |
|---|---|
| `9`, `10` | Temperature sensor of the lid or of the pot defective |
| `11` | Internal communication failed |

A missing pot isn't reported. Other numbers are shown as `Error 12` for example.

### `get-temp-history` (4.6) ✔

```
→ action {"did": "call-4-6", "siid": 4, "aiid": 6, "in": []}
← {"did": "call-4-6", "siid": 4, "aiid": 6, "code": 0, "out": [{"piid": 32, "value": "191eaa2d…"}]}
```

A byte per temperature in °C. `aa` marks the beginning of the next stage. The integration requests the history while the
programs fine rice and quick rice are running. The number of markers is the stage: quickly preheat, absorb water, boil,
gelatinization and slow fire. The text may be enclosed in quotation marks.

### `miIO.info` ✔

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set-start` (4.1) ✔

```
→ action {"did": "call-4-1", "siid": 4, "aiid": 1, "in": [{"piid": 15, "value": "<profile, 176 bytes hex>"}]}
← {"did": "call-4-1", "siid": 4, "aiid": 1, "code": 0, "out": []}
```

The integration requests the `status` directly before. Cooking is started only if the cooker is idle. **The cooker is
expected to confirm the command even if it ignores it**, because of an invalid profile for example. Please check the
sensor mode.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 0-1 | Type of the cooker | ⊘ never modified |
| 2 | Position. `0` to `3`: programs with the ids 1 to 4, `4`: favorite, `5`: used once | ✔ see below |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: favorite, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ✔ |
| 17-18 | Rice id | ✘ |
| 19 | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ fine rice only |
| 174-175 | Checksum, CRC-16/XMODEM of the bytes 0-173 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

The position decides whether the started profile is stored at the cooker:

- **Fine rice, quick rice, congee and keep warm (ids 1 to 4) replace the stored recipe permanently**, including the
  taste, the duration and auto keep warm. This applies to own recipes with these ids, too.
- Recipes with an id above 4 are sent with the position `5` and without the flag `80`. They are used once and don't
  replace the favorite.

A delayed start is the time until the meal is ready. It doesn't depend on the clock of the cooker.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 | 60 min | yes | yes | yes |
| Quick rice | 2 | 40 min | yes | yes | no |
| Congee | 3 | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 | 1-1440 min (1440) | no | no | no |
| Stew | 5 | 30-240 min (60) | yes | yes | no |
| Yogurt | 6 | 360-720 min (480) | no | no | no |
| Baby congee | 7 | 150-240 min (180) | yes | yes | no |
| Cake | 9 | 50-60 min (60) | no | no | no |
| Stewed soup | 10 | 90-240 min (120) | yes | yes | no |
| Reheat | 11 | 25-35 min (30) | no | yes | no |
| Oden | 12 | 90 min | yes | yes | no |
| Warm up rice | 13 | 25-35 min (30) | no | yes | no |
| Tasty rice | 14 | 70 min | yes | yes | no |
| Extra quick rice | 15 | 30 min | yes | yes | no |
| Nasi lemak | 16 | 60 min | yes | yes | no |
| Chicken rice | 17 | 60 min | yes | yes | no |
| Nasi kerabu | 18 | 60 min | yes | yes | no |

**Don't use the profiles of other models**, even if they have got the same length.

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cancel-cooking` (4.2) ✔

```
→ action {"did": "call-4-2", "siid": 4, "aiid": 2, "in": []}
```

Stops cooking, keeping warm and a delayed start.

### `set-menu` (4.3) ✘

Stores a recipe at the cooker without starting it. The parameter `15` is the profile.

## Settings

### `set-show-led` (4.7) ✔

```
→ action {"did": "call-4-7", "siid": 4, "aiid": 7, "in": [{"piid": 34, "value": 1}]}
```

`1` is expected to keep the display switched on, `0` to switch it off after a while. The names of the public
specification (`0`: En-show-led, `1`: Dis-show-led) can be understood the other way round. Please report if the switch is
inverted.

## To do

1. **Test at a real device** ([#66](https://github.com/syssi/xiaomi_cooker/issues/66)): state, start, stop, start delay
   and the display setting.
2. Add example responses of the device to this document.
3. Optional: store a favorite by `set-menu`.
