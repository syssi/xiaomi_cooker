# chunmi.cooker.k1pro1 – miIO commands and their support

This document lists the known commands of the cooker and shows how far they are supported by this integration. The
code of the model is located at `devices/chunmi/cooker/k1pro1.py`.

**Nothing was verified at a real `chunmi.cooker.k1pro1` yet.** The commands and responses are the expected ones, the examples weren't
recorded at a device. Please add the responses of a real device to
[#11](https://github.com/syssi/xiaomi_cooker/issues/11).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `set_start` | Start a cooking profile | ✔ |
| `cancel_cooking` | Stop cooking | ✔ |
| `miIO.info` | Model and firmware version | ✔ |
| `get_interaction`, `set_interaction` | Display and tone settings | ◐ |
| `recover_cooking` | Unknown, probably continue cooking | ✘ |
| `get_step_cookdata` | Unknown, probably data of the cooking process | ✘ |
| `set_menu` | Store a recipe at the menu of the cooker | ✘ |
| `get_temp_history` | Temperatures of the current cooking process | ⊘ `get_prop` provides the current one |
| `set_cancel` | Stop cooking | ⊘ `cancel_cooking` is used |
| `set_cookmenu`, `set_cookstart`, `start_cook` | Select and start a built-in program | ⊘ `set_start` is used |
| `set_taste` | Change the taste | ⊘ part of the profile |
| `set_delete`, `set_sequence` | Delete and sort the recipes of the menu | ⊘ |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, duration and temperature | ✔ | |
| Show the remaining time | ◐ | Unknown while the cooker waits for a delayed start |
| Show the stage | ◐ | The names are known for fine rice and quick rice only |
| Start and stop a program | ✔ | |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Show the reason of a failure | ✔ | Sensor error |
| Show whether the lid is open | ✔ | Unknown while the cooker is idle |
| Favorite | ⊘ | The cooker has a menu of recipes instead |
| Keep the display switched on | ✔ | Switch display always on |
| Other device settings | ✘ | See [get_interaction](#get_interaction-set_interaction-) |

## Reading

### `get_prop` ◐

```
→ get_prop ["status"]
← [1]
```

The cooker must be asked for each property separately because python-miio adds a space between multiple names. The
integration requests the used properties only.

| Name | Meaning | Support |
|---|---|---|
| `status` | Operation mode, see below | ✔ sensor mode |
| `menu` | Position at the menu (1 byte), recipe id (4 bytes) and name (GBK), hex | ✔ sensor program, the name isn't used |
| `phase` | Cooking stage | ◐ sensors program phase and program phase id |
| `temp` | Current temperature in °C | ✔ sensor temperature |
| `t_left` | Remaining minutes. The elapsed ones if the program is keep warm | ✔ sensor remaining |
| `t_cook` | Cooking duration in minutes | ✔ sensor duration |
| `rice` | Rice id, hex | ✔ sensor rice id |
| `taste` | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| `t_pre` | Time of day at which the meal is ready if the start is delayed | ✘ |
| `t_kw` | Time of keeping warm | ✘ |
| `autokw` | Auto keep warm | ✘ |
| `favs` | Unknown | ✘ |
| `errorcode` | Error number, `0` if there is none. See below | ✔ sensor error |
| `t_start`, `t_finish` | Start and end | ✘ |
| `c_enable` | `1`: the lid is open. Evaluated unless the cooker is idle | ✔ binary sensor lid |
| `covertimeout` | Probably the time until cooking is canceled because of the open lid | ✘ |
| `fire`, `en_warm`, `t_pre1` to `t_pre8`, `t_cook1` to `t_cook8` | Unknown | ⊘ |
| `version` | Firmware version | ⊘ provided by `miIO.info` |

The meaning of the error numbers wasn't verified at a real cooker:

| Error number | Meaning |
|---|---|
| `1` | The lid is open |
| `2` | No pot |
| `3`, `4` | Voltage too high or too low |
| `5`, `6` | Lid or pot too hot |
| `7` | Electronics too hot |
| `8` | Temperature sensor of the electronics defective |
| `9`, `10` | Temperature sensor of the lid or of the pot defective |
| `11` | Internal communication failed |

Other numbers are shown as `Error 12` for example.

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `5`, `6` | Adjusted at the cooker | ✔ `adjusting`, handled as idle |
| `8` | Failure | ✔ `error` and sensor error |
| `9` | Cooking is finished | ✔ `finished`, handled as idle |

### `get_temp_history` ⊘

The current temperature is always part of `get_prop`.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.cooker.k1pro1", "fw_ver": "…", "hw_ver": "esp32", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ✔

```
→ set_start ["<name, 30 bytes hex>,,,<profile, 132 bytes hex>"]
← ["ok"]
```

The cooker expects the name of the recipe (GBK) in front of the profile. A single string is sent instead of two
parameters because python-miio would add a space between them, which isn't expected to work.

- `ok` is expected even if the cooker is already cooking, `4` if the checksum is wrong. The response isn't evaluated by the integration, the state shows whether cooking was started.
- Recipes with an id of 5 or higher are started as temporary ones. They aren't expected to replace a recipe which is stored at the cooker.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 2 | Position at the menu | ✔ `05` (temporary) if the recipe id is 5 or higher |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: the recipe is stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ `80` is removed if the recipe id is 5 or higher |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hour at which the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minute at which the meal is ready | ✔ |
| 19 | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ fine rice only |
| 130-131 | Checksum, CRC-16/XMODEM of the bytes 0-129 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

A delayed start is a time of day. The clock of the cooker must be correct.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | yes |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 (`0004`) | 1440 min | no | no | no |
| Brown rice | 5 (`0005`) | 100 min | yes | yes | no |
| Stewed soup | 6 (`0006`) | 60-240 min (60) | yes | yes | no |
| Cake | 7 (`0007`) | 40-60 min (50) | no | no | no |
| Yogurt | 8 (`0008`) | 360-720 min (480) | no | no | no |
| Tasty rice | 9 (`0009`) | 75 min | yes | yes | no |
| Reheat | 11 (`000b`) | 10-30 min (25) | no | yes | no |
| Extra quick rice | 10 (`000a`) | 30 min | yes | yes | no |

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cancel_cooking` ✔

```
→ cancel_cooking []
← ["ok"]
```

Stops cooking, keeping warm and a delayed start. `ok` is expected in case of a failure (`status` `8`) too but nothing
is stopped then.

### `set_menu` ✘

```
→ set_menu ["<name>", "<profile>", "00"]
```

Stores a recipe at the menu without starting it. The last value turns the tone on (`01`) or off (`00`).

## Settings

### `get_interaction`, `set_interaction` ◐

```
→ get_interaction ["en_backlit"]
→ set_interaction [1, 1, 0, 1, 4]
```

The cooker must be asked for each setting separately. All of them are written at once in the order of the table. The
integration retains the other ones.

| Name | Meaning | Support |
|---|---|---|
| `en_backlit` | `1`: the display is always on, `0`: it's switched off after 5 minutes | ✔ switch display always on |
| `en_coverbell` | Tone if the lid is open | ✘ |
| `en_endbell` | Tone if the meal is ready | ✘ |
| `en_push` | Push notifications of the vendor | ⊘ Home Assistant provides notifications on its own |
| `t_covercancel` | Minutes until cooking is canceled if the lid is open, 2-10 | ✘ |

### `set_delete`, `set_sequence`, `set_factory_reset` ⊘

The recipes of the menu are managed at the cooker. `set_factory_reset` is **dangerous** and won't be implemented.

## Wi-Fi module ⊘

These commands aren't specific to cookers. The responses were recorded at a `chunmi.cooker.normal2`.

| Command | Example response | Reason |
|---|---|---|
| `miIO.wifi_assoc_state` | `{"state": "ONLINE", "auth_fail_count": 0, "conn_succes_count": 1, "conn_fail_count": 0, "dhcp_fail_count": 0}` | Diagnosis of the Wi-Fi connection only |
| `miIO.get_ota_state` | `["idle"]` | Updates are left to the vendor |
| `miIO.get_ota_progress` | `101` | See above |
| `miIO.ota`, `miIO.ota_install` | | **Dangerous:** installs firmware |
| `miIO.config_router` | | Changes the Wi-Fi network, the device may become unreachable |
| `miIO.restore` | | **Dangerous:** deletes the Wi-Fi configuration |
| `miIO.reboot` | | Not needed |

## Events ⊘

The cooker reports events to the vendor's cloud only, they can't be requested locally. The end of cooking is
recognizable by the mode.

## To do

1. **Test at a real device** ([#11](https://github.com/syssi/xiaomi_cooker/issues/11)): state, start, stop and start delay.
2. Add example responses of the device to this document.
3. Support the other settings of `get_interaction` and `set_interaction`.
4. Optional: calculate the remaining time of a delayed start from `t_pre`.
