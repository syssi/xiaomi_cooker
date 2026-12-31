# chunmi.cooker.eh1 – miIO commands and their support

This document lists the known commands of the cooker and shows how far they are supported by this integration. The
code of the model is located at `devices/chunmi/cooker/eh1.py`.

**The commands weren't verified one by one.** The values of `get_prop` are taken from the tests of python-miio, the other
responses are the expected ones. Please open an issue if your cooker responds differently.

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
| `set_start` | Start a cooking profile | ◐ |
| `cancel_cooking` | Stop cooking | ✔ |
| `miIO.info` | Model and firmware version | ✔ |
| `set_menu` | Store a profile as favorite | ✘ |
| `set_info` | Keep the display switched on | ◐ |
| `set_cancel` | Stop cooking | ⊘ `cancel_cooking` is used |
| `set_cookmenu`, `set_cookstart` | Select and start a built-in program | ⊘ `set_start` is used |
| `set_delete` | Delete a recipe | ⊘ |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration, temperature and stage | ✔ | |
| Start and stop a program | ✔ | |
| Duration, auto keep warm | ✔ | If supported by the program |
| Start delay | ◐ | Not tested at a real cooker, see [set_start](#set_start-) |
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

The cooker must be asked for each property separately because python-miio adds a space between multiple names.

| Name | Example | Meaning | Support |
|---|---|---|---|
| `status` | `1` | Operation mode, see below | ✔ sensor mode |
| `phase` | `0` | Cooking stage | ✔ sensors program phase and program phase id |
| `menu` | `0101000000000000000000000000000000000002` | The last bytes are the recipe id | ✔ sensor program |
| `t_cook` | `60` | Cooking duration in minutes | ✔ sensor duration |
| `t_left` | `3600` | Remaining seconds while cooking | ✔ sensor remaining |
| `t_pre` | `0` | Minutes until the meal is ready if the start is delayed | ✔ sensor remaining |
| `taste` | `8` | Taste | ✔ sensor taste |
| `temp` | `27` | Current temperature in °C | ✔ sensor temperature |
| `rice` | `60` | Rice id | ✔ sensor rice id |
| `favs` | `00000afe` | Recipe id of the favorite, hex. `ffffffff`: none | ✔ sensor favorite |
| `t_kw` | `0` | Time of keeping warm | ✘ requested but not shown |
| `akw` | `1` | Auto keep warm. `1`: on, `2`: off | ✘ requested but not shown |
| `setting` | `0` | Value of `set_info` | ✔ switch display always on |
| `code` | `0` | Error number, `0` if there is none. See below | ✔ sensor error |
| `t_start`, `t_finish` | `0` | Always `0` expected | ⊘ |
| `version` | `13` | Firmware version (`0013`) | ⊘ provided by `miIO.info` |
| `en_warm`, `t_congee`, `t_love`, `boil` | | Unknown | ⊘ |
| `cookPhase`, `profile` | hex | Details of the current stage and the current profile | ✘ not requested |

Expected error numbers: `9` and `10` if the temperature sensor of the lid or of the pot is defective, `11` if the internal
communication failed. Other numbers are shown as `Error 2` for example.

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `6` | Expected: adjusted at the cooker | ✔ `adjusting`, handled as idle |

### `get_temp_history` ✔

```
→ get_temp_history []
← ["1615…"]                                   while cooking, a byte per temperature in °C
← [1]                                         expected if the cooker is idle: a number instead of a string
```

The integration requests the history while cooking and keeping warm and uses the last value only.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.cooker.eh1", "fw_ver": "…", "hw_ver": "esp32", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ◐

```
→ set_start ["<profile, 176 bytes hex>"]
← [1]
```

| Response | Expected meaning | Support |
|---|---|---|
| `1` | Accepted, or ignored because the cooker is already cooking | ✘ not evaluated |
| `4` | Wrong checksum | ✘ not evaluated, the integration validates the checksum before |

Recipes with an id of 5 or higher are started as temporary ones. They aren't expected to replace a recipe which is stored at the cooker.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 2 | Position at the menu | ✔ `05` (temporary) if the recipe id is 5 or higher |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: the recipe is stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ `80` is removed if the recipe id is 5 or higher |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hours until the meal is ready | ◐ |
| 15 | Bit `80`: auto keep warm. The other bits are the minutes until the meal is ready | ◐ |
| 174-175 | Checksum, CRC-16/XMODEM of the bytes 0-173 | ✔ |
| Others | Name and heating curve | ⊘ never modified |

The delayed start is a period, not a time of day: the clock of the cooker doesn't matter. The integration adds the
duration of the program to the start delay, as it does for the `chunmi.cooker.eh402`. An owner
confirmed that the delayed start works (#167). The exact time wasn't verified yet.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | no |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no |
| Cake | 2814 (`0afe`), 9 (`0009`) is known too | 55-60 min (60) | yes | yes | no |
| Keep warm | 4 (`0004`) | 1-1440 min | yes | yes | no |
| Stew | 5 (`0005`) | 30-240 min (60) | yes | yes | no |
| Yogurt | 6 (`0006`) | 360-720 min (480) | yes | yes | no |
| Baby congee | 7 (`0007`) | 150-240 min (180) | yes | yes | no |
| Instant noodles | 8 (`0008`) | 20 min | yes | yes | no |
| Reheat | 11 (`000b`) | 25-35 min (30) | yes | yes | no |
| Stewed soup | 10 (`000a`) | 90-240 min (120) | yes | yes | no |
| Oden | 12 (`000c`) | 90 min | yes | yes | no |
| Warm up rice | 13 (`000d`) | 25-35 min (30) | yes | yes | no |
| Tasty rice | 14 (`000e`) | 70 min | yes | yes | no |
| Extra quick rice | 15 (`000f`) | 30 min | yes | yes | no |

Start delay and auto keep warm are offered for all programs. It isn't known whether the cooker accepts them for each one.
Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `cancel_cooking` ✔

```
→ cancel_cooking []
← [1]
```

Stops cooking. `2` is expected if the cooker isn't cooking, the response isn't evaluated.

### `set_menu` ✘

```
→ set_menu ["<profile, 176 bytes hex>"]
← [1]
```

Probably stores a profile as favorite. Same responses as `set_start`.

### `set_cancel`, `set_cookmenu`, `set_cookstart` ⊘

`set_cancel []` is expected to have the same effect as `cancel_cooking`. `set_cookmenu ["01"]` selects one of five
built-in programs and `set_cookstart []` starts it. `set_start` supports all options instead.

## Settings

### `set_info` ◐

```
→ set_info ["01"]
← [1]
```

Stores a single byte (two hex digits) which is reported as decimal number by the property `setting`. It's changed only
while the cooker is idle. The command is confirmed but ignored otherwise.

| Flag | Meaning | Support |
|---|---|---|
| `0x01` | The display is always on instead of being switched off after some minutes | ✔ switch display always on |
| `0x02` | Disables the push notifications of the vendor | ⊘ retained |
| `0x04` | Changes which programs are shown by the display | ✘ retained |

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

The cooker reports events to the vendor's cloud only, they can't be requested locally: failures of the temperature
sensors, meal is ready. The end of cooking is recognizable by the mode.

## To do

1. **Test the start delay** at a real cooker: cooking should begin after the delay.
2. Evaluate the responses of `set_start` and `cancel_cooking`.
3. Support `set_menu`.
4. Verify the meaning of `status` `6`.
