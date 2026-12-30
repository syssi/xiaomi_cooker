# xiaomi.cooker.cmk7 – MIoT properties and actions and their support

This document lists the known properties and actions of the cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/xiaomi/cooker/cmk7.py`. The common parts of the MIoT cookers
are located at `devices/chunmi/cooker/miot.py` and based on the `MiotDevice` of python-miio.

**Nothing was verified at a real `xiaomi.cooker.cmk7` yet.** The commands and responses are the expected ones, the
examples weren't recorded at a device. Please add the responses of a real device to
[#72](https://github.com/syssi/xiaomi_cooker/issues/72).

The cooker uses the MIoT protocol. The commands of the other cookers (`get_prop`, `set_start`, …) don't exist. There are
`get_properties`, `set_properties` and `action` instead, which address a property by `siid` and `piid` and an action by
`siid` and `aiid`. The numbers are part of the
[public specification](https://home.miot-spec.com/spec/xiaomi.cooker.cmk7).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Action | Name | Purpose | Support |
|---|---|---|---|
| 2.1 | `start-cook` | Start a cooking profile | ✔ |
| 2.2 | `cancel-cooking` | Stop cooking, confirm the end | ✔ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time and duration | ✔ | |
| Show the temperature and the stage | ◐ | While cooking fine rice only |
| Start and stop a program | ✔ | The cooker must be idle |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Own recipes | ✔ | Profiles of 182 bytes |
| Show the reason of a failure | ✔ | Sensor error |
| Change the duration of auto keep warm | ✘ | 4 hours |
| Select the type of rice | ✘ | |

## Reading

### `get_properties` ◐

```
→ get_properties [{"did": "status", "siid": 2, "piid": 1}, …]
← [{"did": "status", "siid": 2, "piid": 1, "code": 0, "value": 1}, …]
```

All properties are requested at once and assigned by `siid` and `piid`. A property is skipped if its `code` isn't `0`.

| Property | Name | Meaning | Support |
|---|---|---|---|
| 2.1 | `status` | Operation mode, see below | ✔ sensor mode |
| 2.2 | `fault` | Error number, `0` if there is none. See below | ✔ sensor error |
| 2.4 | `cook-mode` | Program. **Never write it:** `8`, `9` and `10` belong to the reset of the cooker | ⊘ dangerous |
| 2.6 | `auto-keep-warm` | Auto keep warm | ✘ |
| 2.7 | `left-time` | Seconds until the meal is ready. The elapsed ones if the program is keep warm | ✔ sensor remaining |
| 2.8 | `target-time` | Cooking duration in minutes | ✔ sensor duration |
| 2.9 | `recipe-id` | Recipe id | ✔ sensor program |
| 2.10 | `reservation-left-time` | Remaining minutes of a delayed start | ⊘ see 2.7 |
| 2.11 | `keep-warm-time` | Minutes of keeping warm | ✘ |
| 2.12 | `rice-type` | Rice id | ✔ sensor rice id |
| 2.14 | `texture` | `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| 2.15 | `recipe-type` | `0`: official, `1`: cloud, `2`: own recipe | ✘ |
| 2.17 | `cook-temp-history` | Temperatures of the current cooking process, see below | ✔ |

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Waiting for the delayed start | ✔ `pre_cook` |
| `4` | Keeping warm | ✔ `auto_keep_warm` |
| `5` | Failure | ✔ `error` and sensor error |
| `6` | The firmware is updated | ✔ `updating`, handled as idle but can't be started |
| `7` | Cooking is finished | ✔ `finished`, handled as idle |

| `fault` | Meaning |
|---|---|
| `9`, `10` | Temperature sensor of the lid or of the pot defective |
| `11` | Internal communication failed |

A missing pot isn't reported. Other numbers are shown as `Error 12` for example.

### `cook-temp-history` (2.17) ✔

```
→ get_properties [{"did": "2-17", "siid": 2, "piid": 17}]
← [{"did": "2-17", "siid": 2, "piid": 17, "code": 0, "value": "0000191eaa2d…"}]
```

Two bytes which contain the length of the data and a byte per temperature in °C. `aa` marks the beginning of the next
stage. The integration requests the history while the program fine rice is running. The last temperature is shown, the
number of markers is the stage: quickly preheat, absorb water, boil, gelatinization and slow fire.

### `miIO.info` ✔

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `start-cook` (2.1) ✔

```
→ action {"did": "call-2-1", "siid": 2, "aiid": 1, "in": [
    {"piid": 8, "value": 0}, {"piid": 6, "value": true}, {"piid": 12, "value": 1}, {"piid": 14, "value": 1},
    {"piid": 10, "value": 0}, {"piid": 9, "value": 1}, {"piid": 16, "value": "<profile, 182 bytes hex>"}]}
← {"did": "call-2-1", "siid": 2, "aiid": 1, "code": 0, "out": []}
```

The cooker expects all seven parameters in this order. An error is shown if the `code` isn't `0`.

| Parameter | Meaning |
|---|---|
| 8 | Duration in minutes, `0` if it can't be changed |
| 6 | Auto keep warm, `true` or `false` |
| 12 | Rice id, `1` by default |
| 14 | Taste. `0`: soft, `1`: moderate, `2`: rigid. `1` if the program doesn't support it |
| 10 | Minutes until the meal is ready, `0` to start immediately |
| 9 | Recipe id |
| 16 | Profile. It contains the other values, too. The integration keeps them consistent |

The integration requests the `status` directly before. Cooking is started only if the cooker is idle or the previous
program is finished.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ✔ |
| 19 | Taste in percent. `33`: soft, `66`: moderate, `100`: rigid | ✔ fine rice only |
| 23-24 | Duration of auto keep warm (hours, minutes) | ◐ 4 hours if the profile doesn't define it |
| 180-181 | Checksum, CRC-16/XMODEM of the bytes 0-179 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

**The programs 1 to 6 are expected to replace the stored recipe of the same program permanently**, including the taste,
the duration and auto keep warm. This applies to own recipes with these ids, too. Recipes with a higher id are used once
and replace the last stored recipe only if it has the same id.

A delayed start is the time until the meal is ready. It doesn't depend on the clock of the cooker.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 | 60 min | yes | yes | yes |
| Brown rice | 2 | 105 min | yes | yes | no |
| Congee | 3 | 40-240 min (90) | yes | yes | no |
| Stewed soup | 4 | 60-240 min (90) | yes | yes | no |
| Steaming | 5 | 10-60 min (30) | yes | yes | no |
| Warm up rice | 6 | 25-35 min (30) | yes | yes | no |
| Keep warm | 7 | 1-720 min (720) | no | no | no |

**Don't use the profiles of other models.**

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cancel-cooking` (2.2) ✔

```
→ action {"did": "call-2-2", "siid": 2, "aiid": 2, "in": []}
```

Stops cooking, keeping warm and a delayed start. Confirms the end if cooking is finished. The cooker is expected to
report an error if there is nothing to stop.

## To do

1. **Test at a real device** ([#72](https://github.com/syssi/xiaomi_cooker/issues/72)): state, start, stop and start delay.
2. Add example responses of the device to this document.
3. Optional: select the type of rice and the duration of auto keep warm.
