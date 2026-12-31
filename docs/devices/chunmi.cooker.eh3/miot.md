# chunmi.cooker.eh3 – MIoT properties and actions and their support

This document lists the known properties and actions of the cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/chunmi/cooker/eh3.py`. The protocol is the same as the one
of the [chunmi.cooker.wy3](../chunmi.cooker.wy3/miot.md), located at `devices/chunmi/cooker/wy.py` and based on the
`MiotDevice` of python-miio. The profiles, the recipe ids, the
error numbers and the property 3.21 differ.

**Nothing was verified at a real `chunmi.cooker.eh3` yet.** The commands and responses are the expected ones, the
examples weren't recorded at a device. Please add the responses of a real device to
[#55](https://github.com/syssi/xiaomi_cooker/issues/55).

The cooker uses the MIoT protocol. The commands of the other cookers (`get_prop`, `set_start`, …) don't exist. There are
`get_properties`, `set_properties` and `action` instead, which address a property by `siid` and `piid` and an action by
`siid` and `aiid`. The numbers are part of the
[public specification](https://home.miot-spec.com/spec/chunmi.cooker.eh3).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Action | Name | Purpose | Support |
|---|---|---|---|
| 3.1 | `cooking-start` | Start a cooking profile | ✔ |
| 3.2 | `cooking-cancel` | Stop cooking, confirm the end | ✔ |
| 3.3 | `set-menu` | Store a recipe at the cooker | ✘ |
| 3.4 | `factory-reset` | Factory reset | ⊘ dangerous |
| 3.5, 3.6 | `set-setting`, `get-setting` | Display and notification settings | ◐ |
| 3.9 | `get-temp-history` | Temperatures of the current cooking process | ✔ |
| 3.7 | `get-inspection-data` | Current temperatures | ◐ temperature of the lid |
| 3.8, 3.10 | `get-log-data`, `get-selfcheck` | Diagnosis of the vendor | ⊘ |
| 2.1, 2.2 | `start-cook`, `cancel-cooking` | Start a built-in program and stop | ⊘ 3.1 and 3.2 are used |
| 4.1 to 4.3 | `start-check`, `stop-check`, `sync-manual-check` | Self-check | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time and duration | ✔ | |
| Show the temperature | ✔ | Temperature of the lid |
| Show the stage | ◐ | While cooking fine rice and extra quick rice only. Unknown if the history is empty |
| Start and stop a program | ✔ | The cooker must be idle |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Own recipes | ✔ | Profiles of 176 bytes |
| Show the reason of a failure | ✔ | Sensor error |
| Keep the display switched on | ✔ | Switch display always on |
| Change the recipe which is stored at the cooker | ✘ | |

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
| 3.1 | `menu-id` | Recipe id | ✔ sensor program |
| 3.2 | `cook-total-time` | Cooking duration in minutes | ✔ sensor duration |
| 3.3 | `left-time` | Seconds until the meal is ready. The elapsed ones if the program is keep warm | ✔ sensor remaining |
| 3.8 | `rice-type` | Rice id | ✔ sensor rice id |
| 3.9 | `taste` | `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| 3.21 | `boil` | Expected to report that the water is boiling and the noodles can be added. It's the missing pot at the `chunmi.cooker.wy3` | ✘ not verified at a real cooker |
| 3.22 | `finish-timestamp` | Time when the meal is ready | ✘ |
| 3.4 | `keepwarm-time` | Minutes of keeping warm | ✘ |
| 3.5 | `auto-keepwarm-flag` | Auto keep warm | ✘ |
| 3.6 | `recipe-type` | `0`: built-in, `1`: official, `2`: own recipe | ✘ |
| 3.7 | `pre-left-time` | Minutes until cooking starts | ✘ |
| 1.5 | | Serial number | ⊘ |
| 4.2, 4.3 | `self-check-results`, `manual-check-results` | Self-check | ⊘ |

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
| `1`, `2` | Voltage too high or too low |
| `3`, `4` | Pot or lid too hot |
| `5`, `6` | Temperature sensor of the lid or of the pot defective |
| `7` | Internal communication failed |

A missing pot isn't reported. Other numbers are shown as `Error 8` for example.

### `get-inspection-data` (3.7) ◐

```
→ action {"did": "call-3-7", "siid": 3, "aiid": 7, "in": []}
← {…, "code": 0, "out": [{"piid": 15, "value": "\"Voltage_234\",\"TopTemp_91\",\"BottomTemp_84\",\"IgbtTemp_48\",…"}]}
```

It was observed at a real `chunmi.cooker.wy3` and is expected to work here, too. The values are available at any time.

| Name | Meaning | Support |
|---|---|---|
| `TopTemp` | Temperature of the lid in °C | ✔ sensor temperature |
| `BottomTemp` | Temperature of the pot in °C | ✘ |
| `IgbtTemp` | Temperature of the electronics in °C | ✘ |
| `Voltage` | Voltage in V | ✘ |
| `CommunicationState` | `0`: no failure expected | ⊘ |

If the cooker rejects the action, the last temperature of the history is shown.

### `get-temp-history` (3.9) ✔

```
→ action {"did": "call-3-9", "siid": 3, "aiid": 9, "in": []}
← {"did": "call-3-9", "siid": 3, "aiid": 9, "code": 0, "out": [{"piid": 18, "value": "0000191eaa2d…"}]}
```

Two bytes which contain the length of the data and a byte per temperature in °C. `aa` marks the beginning of the next
stage. The integration requests the history while the programs fine rice and extra quick rice are running. The number of
markers is the stage: quickly preheat, absorb water, boil, gelatinization and slow fire. A real
`chunmi.cooker.wy3` answered `0000` even while it was cooking. The stage is unknown in this case.

### `miIO.info` ✔

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `cooking-start` (3.1) ✔

```
→ action {"did": "call-3-1", "siid": 3, "aiid": 1, "in": [{"piid": 10, "value": "<profile, 176 bytes hex>"}]}
← {"did": "call-3-1", "siid": 3, "aiid": 1, "code": 0, "out": []}
```

The cooker expects each parameter including its `piid`. An error is shown if the `code` isn't `0`.

The integration requests the `status` directly before. Cooking is started only if the cooker is idle. If the previous
program is finished (`7`), the end is confirmed by `cooking-cancel` first.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 2 | Position at the menu. `1` to `4`: buttons, `4` or above: other recipes | ✔ see below |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ✔ |
| 19 | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ fine rice only |
| 174-175 | Checksum, CRC-16/XMODEM of the bytes 0-173 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

The recipe id decides whether the started profile is stored at the cooker:

- **Ids 1 to 4 (extra quick rice, fine rice, congee and keep warm) replace the stored recipe permanently**, including the
  taste, the duration and auto keep warm. This applies to own recipes with these ids, too.
- Ids above 4 are used once and don't replace a stored recipe. The only exception is the additional recipe of the menu
  if it has the same id.

Recipes with an id above 4 are sent with the position `5` and without the flag `80`.

A delayed start is the time until the meal is ready. It doesn't depend on the clock of the cooker. Extra quick rice is
expected to take 40 instead of 28 minutes if the start is delayed. The integration takes it into account.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 2 | 60 min | yes | yes | yes |
| Extra quick rice | 1 | 28 min | yes | yes | no |
| Congee | 3 | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 | 1-1440 min (1440) | no | no | no |
| Stew | 5 | 30-240 min (60) | yes | yes | no |
| Yogurt | 6 | 360-720 min (480) | no | no | no |
| Baby congee | 7 | 150-240 min (180) | yes | yes | no |
| Instant noodles | 8 | 20 min | no | no | no |
| Cake | 9 | 55-60 min (60) | no | no | no |
| Stewed soup | 10 | 90-240 min (120) | yes | yes | no |
| Reheat | 11 | 25-35 min (30) | no | yes | no |
| Oden | 12 | 90 min | yes | yes | no |
| Brown rice | 13 | 105 min | yes | yes | no |
| Tasty rice | 14 | 70 min | yes | yes | no |

**Don't use the profiles of the `chunmi.cooker.eh1`.** They have got the same length but belong to another cooker.

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cooking-cancel` (3.2) ✔

```
→ action {"did": "call-3-2", "siid": 3, "aiid": 2, "in": []}
```

Stops cooking, keeping warm and a delayed start. Confirms the end if cooking is finished. The cooker is expected to
report an error if there is nothing to stop.

### `set-menu` (3.3) ✘

The parameter `11` is `info_<profile>,bell_01`. Stores a recipe at the cooker without starting it. `bell_00` turns the
tone off.

## Settings

### `set-setting` (3.5), `get-setting` (3.6) ◐

```
→ action {"did": "call-3-6", "siid": 3, "aiid": 6, "in": []}
← {…, "code": 0, "out": [{"piid": 12, "value": "00050000"}]}
→ action {"did": "call-3-5", "siid": 3, "aiid": 5, "in": [{"piid": 12, "value": "01050000"}]}
```

Four bytes are reported and written. All settings are written at once. The integration retains the other ones.

| Byte | Meaning | Support |
|---|---|---|
| 0 | `01`: the display is always on | ✔ switch display always on |
| 1 | Probably the minutes until the display is switched off. `05` by default | ⊘ |
| 2 | `01`: no notification of the vendor if the meal is ready | ⊘ |
| 3 | Probably the display of the cooking type | ⊘ |

## To do

1. **Test at a real device** ([#55](https://github.com/syssi/xiaomi_cooker/issues/55)): state, start, stop and start delay.
2. Add example responses of the device to this document.
3. Optional: store a recipe by `set-menu`.
