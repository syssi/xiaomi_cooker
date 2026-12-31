# chunmi.cooker.eh402 – miIO commands and their support

This document lists the known commands of the cooker and shows how far they are supported by this integration. The
code of the model is located at `devices/chunmi/cooker/eh402.py`.

**Nothing was verified at a real `chunmi.cooker.eh402` yet.** The commands and responses are the expected ones, the examples weren't
recorded at a device. Please add the responses of a real device to
[#36](https://github.com/syssi/xiaomi_cooker/issues/36).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `get_temp_history` | Temperatures of the current cooking process | ✔ |
| `set_start` | Start a cooking profile | ✔ |
| `cancel_cooking` | Stop cooking | ✔ |
| `miIO.info` | Model and firmware version | ✔ |
| `set_menu` | Store a profile as favorite | ✘ |
| `set_info` | Keep the display switched on | ✔ |
| `set_cancel` | Stop cooking | ⊘ `cancel_cooking` is used |
| `set_cookmenu`, `set_cookstart`, `start_cook` | Select and start a built-in program | ⊘ `set_start` is used |
| `set_delete` | Delete a recipe | ⊘ |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration and temperature | ✔ | |
| Show the stage | ◐ | Number only, the names are unknown |
| Start and stop a program | ✔ | |
| Duration, start delay, auto keep warm | ✔ | If supported by the program |
| Show the favorite | ✔ | |
| Show the reason of a failure | ✔ | Sensor error |
| Keep the display switched on | ✔ | Switch display always on, the cooker must be idle |
| Change the favorite, taste | ✘ | |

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
| `phase` | Cooking stage | ◐ sensor program phase id, number only |
| `menu` | The last four bytes (8 characters) are the recipe id | ✔ sensor program |
| `t_cook` | Cooking duration in minutes | ✔ sensor duration |
| `t_left` | Remaining seconds while cooking | ✔ sensor remaining |
| `t_pre` | Minutes until the meal is ready if the start is delayed | ✔ sensor remaining |
| `taste` | Taste | ✔ sensor taste |
| `temp` | Current temperature in °C | ✔ sensor temperature |
| `rice` | Rice id | ✔ sensor rice id |
| `favs` | Recipe id of the favorite, hex. `ffffffff` is expected to mean none | ✔ sensor favorite |
| `t_kw` | Time of keeping warm | ✘ |
| `akw` | Auto keep warm | ✘ |
| `setting` | Value of `set_info` | ✔ switch display always on |
| `code` | Error number, `0` if there is none. See below | ✔ sensor error |
| `cookPhase`, `profile` | Details of the current stage and the current profile | ✘ |
| `version` | Firmware version | ⊘ provided by `miIO.info` |
| `t_start`, `t_finish`, `en_warm`, `t_congee`, `t_love`, `boil`, `cook_mode` | Unknown | ⊘ |

Expected error numbers: `9` and `10` if the temperature sensor of the lid or of the pot is defective, `11` if the internal
communication failed. Other numbers are shown as `Error 2` for example.

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `6` | The start time is adjusted at the cooker | ✔ `adjusting`, handled as idle |
| `10` | Cooking is finished | ✔ `finished`, handled as idle |

### `get_temp_history` ✔

```
→ get_temp_history []
← ["1615…"]                                   while cooking, a byte per temperature in °C
```

The integration requests the history while cooking and keeping warm and uses the last value only.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.cooker.eh402", "fw_ver": "…", "hw_ver": "esp32", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ✔

```
→ set_start ["<profile, 176 bytes hex>"]
```

- The cooker may refuse to start. The response isn't evaluated by the integration, the state shows whether cooking was started.
- Fine rice, quick rice, congee and keep warm are expected to be stored at the cooker. The button of the cooker may use the selected duration afterwards.
- Recipes with an id of 5 or higher are started as temporary ones. They aren't expected to replace a recipe which is stored at the cooker.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 0-1 | Type of the profile (`0102`). The profiles of the `chunmi.cooker.eh1` (`0201`) aren't suitable | ⊘ never modified |
| 2 | Position at the menu | ✔ `05` (temporary) if the recipe id is 5 or higher |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: the recipe is stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ `80` is removed if the recipe id is 5 or higher |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ✔ |
| 174-175 | Checksum, CRC-16/XMODEM of the bytes 0-173 | ✔ |
| Others | Heating curve and unknown values | ⊘ never modified |

The delayed start is a period, not a time of day: the clock of the cooker doesn't matter. The integration adds the
duration of the program to the start delay.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | no |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 (`0004`) | 1-1440 min (1440) | yes | yes | no |
| Stew | 5 (`0005`) | 30-240 min (60) | yes | yes | no |
| Cake | 9 (`0009`) | 50-60 min (60) | no | no | no |
| Yogurt | 10 (`000a`) | 360-720 min (480) | no | no | no |
| Reheat | 13 (`000d`) | 25-35 min (30) | no | yes | no |
| Warm up rice | 14 (`000e`) | 25-35 min (30) | no | yes | no |

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cancel_cooking` ✔

```
→ cancel_cooking []
```

Stops cooking, keeping warm and a delayed start. The response isn't evaluated.

### `set_menu` ✘

```
→ set_menu ["<profile, 176 bytes hex>"]
```

Probably stores a profile as favorite.

### `set_cancel`, `set_cookmenu`, `set_cookstart`, `start_cook` ⊘

`set_cancel []` is expected to have the same effect as `cancel_cooking`. The other commands start a built-in program,
`set_start` supports all options instead.

## Settings

### `set_info` ✔

```
→ set_info ["01"]
```

Stores a single byte (two hex digits) which is reported as decimal number by the property `setting`. It's changed only
while the cooker is idle. The command is confirmed but ignored otherwise.

| Flag | Meaning | Support |
|---|---|---|
| `0x01` | The display is always on instead of being switched off after some minutes | ✔ switch display always on |
| `0x02` | Disables the push notifications of the vendor | ⊘ retained |

All flags are written at once. The integration retains the other ones.

### `set_delete`, `set_factory_reset` ⊘

Deleting recipes isn't useful for Home Assistant. `set_factory_reset` is **dangerous** and won't be implemented.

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

1. **Test at a real device** ([#36](https://github.com/syssi/xiaomi_cooker/issues/36)): state, start, stop and start delay.
2. Add example responses of the device to this document.
3. Find out the names of the stages (`phase`).
4. Optional: evaluate the response of `set_start`, support `set_menu`.
