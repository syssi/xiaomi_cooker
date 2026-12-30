# chunmi.pre_cooker.mini1 – MIoT properties and actions and their support

This document lists the known properties and actions of the pressure cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/chunmi/pre_cooker/mini1.py`. The common parts of the MIoT
cookers are located at `devices/chunmi/cooker/miot.py` and based on the `MiotDevice` of python-miio.

**Nothing was verified at a real `chunmi.pre_cooker.mini1` yet.** The commands and responses are the expected ones, the
examples weren't recorded at a device. Please add the responses of a real device to
[#62](https://github.com/syssi/xiaomi_cooker/issues/62).

The cooker uses the MIoT protocol. The commands of the other cookers (`get_prop`, `set_start`, …) don't exist. There are
`get_properties`, `set_properties` and `action` instead, which address a property by `siid` and `piid` and an action by
`siid` and `aiid`. The numbers are part of the
[public specification](https://home.miot-spec.com/spec/chunmi.pre_cooker.mini1).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Action | Purpose | Support |
|---|---|---|
| 5.1 | Start a cooking profile | ✔ |
| 5.2 | Store a recipe at the cooker | ✘ |
| 5.3 | Reset the cooker. **Never call it** | ⊘ dangerous |
| 5.4 | Stop cooking | ✔ |
| 5.5 | Inspection data | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration and temperature | ✔ | |
| Show the stage | ✔ | Heat up, build up and hold pressure |
| Show the pressure | ✘ | Not reported by the cooker |
| Show whether the lid is locked | ◐ | A missing lid might be reported as locked |
| Start and stop a program | ✔ | The cooker must be idle and the lid locked |
| Duration, start delay, auto keep warm | ✔ | If supported by the program |
| Select the taste | ✘ | |
| Own recipes | ✔ | Profiles of 150 bytes |
| Show the reason of a failure | ✔ | Sensor error |

## Reading

### `get_properties` ✔

```
→ get_properties [{"did": "cook_status", "siid": 5, "piid": 4}, …]
← [{"did": "cook_status", "siid": 5, "piid": 4, "code": 0, "value": 1}, …]
```

All properties are requested at once. A property is skipped if its `code` isn't `0`.

| Property | Meaning | Support |
|---|---|---|
| 2.1 | Operation mode, less detailed than 5.4 | ⊘ see 5.4 |
| 2.2 | Error number | ⊘ see 5.15 |
| 2.5 | **Minutes** until the meal is ready, also during a delayed start. The remaining minutes while keeping warm | ✔ sensor remaining |
| 2.7 | Temperature in °C | ✔ sensor temperature |
| 5.2 | Taste. `0`: rigid, `1`: moderate, `2`: soft, `255`: none | ✔ sensor taste, order of the rice cookers |
| 5.3 | Recipes stored at the cooker | ✘ |
| 5.4 | Operation mode, see below | ✔ sensor mode |
| 5.7 | Recipe id, 8 hexadecimal digits | ✔ sensor program |
| 5.8 | Stage. `1`: heat up, `2`: build up pressure, `3`: hold pressure, `0`: none | ✔ sensor program phase |
| 5.9 | Cooking duration in minutes | ✔ sensor duration |
| 5.10 | Push notification at the end of cooking | ✘ |
| 5.11 | `1`: the lid is locked or missing, `0`: not locked | ✔ binary sensor lid lock |
| 5.12 | Cooking is finished. `0` is written to confirm it | ✔ mode `finished` |
| 5.13 | Type of the recipe | ✘ |
| 5.14 | Auto keep warm of the stored recipes | ✘ |
| 5.15 | Error number, see below | ✔ sensor error |

| 5.4 | Meaning | Support |
|---|---|---|
| `1` | Idle. Finished if 5.12 is set | ✔ `waiting` or `finished` |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `5`, `6` | The clock or the schedule is set at the cooker | ◐ number, handled as idle but can't be started |
| `7` | The lid isn't locked | ✔ `lid_unlocked`, handled as idle but can't be started |
| `8` | Failure | ✔ `error` and sensor error |

| 5.15 | Meaning |
|---|---|
| `3`, `4` | Voltage too high or too low |
| `5` | Pot too hot |
| `10` | Temperature sensor of the pot defective |
| `11` | Internal communication failed |

Other numbers are shown as `Error 12` for example.

### `miIO.info` ✔

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### Start (5.1) ✔

```
→ action {"did": "call-5-1", "siid": 5, "aiid": 1, "in": [{"piid": 1, "value": "<profile, 150 bytes hex>"}]}
← {"did": "call-5-1", "siid": 5, "aiid": 1, "code": 0, "out": []}
```

An error is shown if the `code` isn't `0`. The integration requests the state directly before. Cooking is started only
if the cooker is idle or finished and the lid is reported as locked. The end of the previous program is confirmed first:

```
→ set_properties [{"did": "finish_flag", "siid": 5, "piid": 12, "value": 0}]
```

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 2 | Position. `10`: the recipe is used once and not stored | ✔ see below |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `40`: the start can be delayed, `20`: auto keep warm is possible. `80`: provided as stored recipe, not changed because the position is expected to decide whether a recipe is stored | ✔ |
| 8-9 | Time to build up the pressure (hours, minutes) | ✔ delayed start |
| 10-11 | Longest time the pressure is held | ✔ |
| 12-13 | Shortest time the pressure is held | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ✔ |
| 21 | Additional minutes of a delayed start | ✔ |
| 22 | `55`: the duration can't be changed | ✔ |
| 64-65 | Time the pressure is held. `ffff`: the time of the default level, bit `80`: hours and minutes, otherwise the first byte contains the minutes | ✔ |
| 131 | Default level | ✔ |
| 136-144 | Minutes of the levels 1 to 9 | ✔ |
| 148-149 | Checksum, CRC-16/XMODEM of the bytes 0-147 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

The programs are sent as temporary recipes and aren't expected to replace a stored one. The exception is keep warm: It's
recognized by its position (`4`) and replaces itself. This applies to own recipes with the recipe id 5 and this position,
too.

A delayed start is the time until the meal is ready. It doesn't depend on the clock of the cooker.

Supported programs (the default duration in brackets). The duration is the time the pressure is held:

| Program | Recipe id | Duration | Start delay | Auto keep warm |
|---|---|---|---|---|
| Fine rice | 1 | 6-25 min (16) | yes | yes |
| Congee | 2 | 10-60 min (28) | yes | yes |
| Beef and lamb | 3 | 10-60 min (28) | yes | yes |
| Poultry | 4 | 10-60 min (18) | yes | yes |
| Keep warm | 5 | 24 hours | no | no |
| Stewed soup | 6 | 10-60 min (18) | yes | yes |
| Beans and tendons | 8 | 10-60 min (33) | yes | yes |
| Warm up rice | 11 | 10 min | no | no |
| Pork | 12 | 9-60 min (18) | yes | yes |
| Reheat | 13 | 10 min | yes | yes |

Low temperature cooking (7) and cooking with an open lid (9) aren't provided: The temperature can't be selected and the
integration requires a locked lid.

**Don't use the profiles of other models.** Only the length, the checksum and the default level of a profile are checked,
not its effect. A wrong profile is cooked under pressure.

Other profiles can be added as own recipes or started by the service `xiaomi_miio_cooker.start`.

### Stop (5.4) ✔

```
→ action {"did": "call-5-4", "siid": 5, "aiid": 4, "in": []}
```

Stops cooking, keeping warm and a delayed start. The cooker is expected to report an error if there is nothing to stop,
which is ignored if it's idle. The end of cooking is confirmed afterwards by 5.12 if required. **The pot can still be
under pressure.**

## To do

1. **Test at a real device** ([#62](https://github.com/syssi/xiaomi_cooker/issues/62)): state, lid lock, start, stop and
   start delay.
2. Add example responses of the device to this document.
