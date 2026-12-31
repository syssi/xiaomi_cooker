# chunmi.cooker.normalcd2 – miIO commands and their support

This document lists the known commands of the cooker and shows how far they are supported by this integration. The
code of the model is located at `devices/chunmi/cooker/normalcd2.py`.

**The integration wasn't tested at a real `chunmi.cooker.normalcd2` yet.** The example responses were recorded at a
`chunmi.cooker.normalcd1` ([#25](https://github.com/syssi/xiaomi_cooker/issues/25), firmware `2.0.7_0007`), which is expected to use the same protocol. Everything else is the expected behaviour. Please add the responses of a real device to
[#37](https://github.com/syssi/xiaomi_cooker/issues/37).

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
| `set_cancel` | Stop cooking | ✔ |
| `miIO.info` | Model and firmware version | ✔ |
| `set_menu` | Store a profile as favorite | ✘ |
| `set_interaction` | Keep the display switched on | ✔ |
| `get_temp_history` | Temperatures of the current cooking process | ⊘ `get_prop` provides the current one |
| `cancel_cooking` | Stop cooking | ⊘ `set_cancel` is used |
| `set_taste` | Change the taste | ⊘ part of the profile |
| `set_setting` | Push notifications of the vendor | ⊘ |
| `set_delete` | Delete a recipe | ⊘ |
| `start_cook` | Expected to start one of the four programs of the buttons | ⊘ `set_start` is used |
| `preset_cook` | Unknown | ⊘ `set_start` is used |
| `get_inspection_data`, `get_self_check`, `touchkey_sel_reset` | Probably used by the manufacturer only | ⊘ |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration and temperature | ✔ | |
| Show the stage | ◐ | Number only, the names are unknown |
| Start and stop a program | ✔ | |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Show the favorite | ✔ | |
| Show the reason of a failure | ✔ | Sensor error |
| Change the favorite | ✘ | |
| Keep the display switched on | ✔ | Switch display always on |
| Clock | ✘ | No command to set the clock is known |

## Reading

### `get_prop` ◐

```
→ get_prop ["all"]
← [1, "0000000001", 0, 60, "00000e1060bee2f2", "0000000060bee2f2", "0b1e", 1, 1, 30, 1, 2, 1, 0, 0, 1, 7, 0, 0, 0, 0,
   "0007570a", "00000007", 0]                                                                        idle
← [2, "0000000001", 7, 60, "000005ce60becbce", "0000000060becbce", "1100", 1, 1, 102, 1, 2, 1, 0, 1, 1, 7, 1623114633,
   0, 1623042485, 0, "0007570a", "00000009", 0]                                                      cooking
```

There are 24 values in this order. Names of single properties are supported too but python-miio adds a space between
multiple names, which isn't expected to work.

| # | Name | Example | Meaning | Support |
|---|---|---|---|---|
| 1 | `status` | `2` | Operation mode, see below | ✔ sensor mode |
| 2 | `menu` | `0000000001` | Position at the menu (1 byte, expected to start at `00` for fine rice) and recipe id (4 bytes) | ✔ sensor program |
| 3 | `phase` | `7` | Cooking stage | ◐ sensor program phase id, number only |
| 4 | `t_cook` | `60` | Cooking duration in minutes | ✔ sensor duration |
| 5 | `t_left` | `000005ce60becbce` | Remaining seconds (`05ce`: 24 minutes) and a timestamp. The elapsed time while keeping warm | ✔ sensor remaining |
| 6 | `t_kw` | `0000000060becbce` | Time of keeping warm and a timestamp | ✘ |
| 7 | `t_pre` | `0b1e` | Time of day of the delayed start (`0b1e`: 11:30) | ✘ |
| 8 | `taste` | `1` | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| 9 | `ricekind` | `1` | Type of the rice | ✔ sensor rice id |
| 10 | `temp` | `102` | Current temperature in °C | ✔ sensor temperature |
| 11 | `akw` | `1` | Auto keep warm | ✘ |
| 12 | `coverStatus` | `2` | State of the lid, the meaning of the numbers is unknown | ✘ |
| 13 | `cook_mode` | `1` | Expected to be the program: `1` fine rice, `2` quick rice, `3` congee, `4` keep warm | ⊘ see `menu` |
| 14 | `c_led` | `0` | `1`: the display is always on, `0`: it's switched off after some minutes | ✔ switch display always on |
| 15 | `get_setting` | `0` | Push notifications of the vendor | ⊘ |
| 16 | `get_sync` | `1` | Unknown | ⊘ |
| 17 | `d_delay_cancel` | `7` | Unknown | ⊘ |
| 18 | `s_time` | `1623114633` | Timestamp of the last start | ✘ |
| 19 | `finish_status` | `0` | Expected values: `0`: cooking or never used, `2`: stopped by the user, `1`: finished regularly | ✘ |
| 20 | `f_time` | `1623042485` | Timestamp of the last end | ✘ |
| 21 | `sysFunction` | `0` | Unknown | ⊘ |
| 22 | `version` | `0007570a` | Firmware version (`0007`) and another number | ⊘ provided by `miIO.info` |
| 23 | `mylove` | `00000007` | Recipe id of the favorite | ✔ sensor favorite |
| 24 | `e_code` | `0` | Error number, `0` if there is none. See below | ✔ sensor error |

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
| `4` | Waiting for the delayed start | ✔ `pre_cook`. The remaining time is unknown because it doesn't include the delay |
| `5` | Unknown, not expected to be cooking | ◐ handled as idle, shown as unknown |
| `6` | Adjusted at the cooker | ◐ handled as idle, shown as unknown |
| `8` | Failure | ✔ `error` and sensor error |

### `get_temp_history` ⊘

```
→ get_temp_history []
```

No response is known. The current temperature is always part of `get_prop`.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.cooker.normalcd2", "fw_ver": "…", "hw_ver": "esp32", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ✔

```
→ set_start ["<profile, 133 bytes hex>"]
← [1]                                         expected
```

- The response is expected to be the same even if the checksum is wrong or the cooker is already cooking. The state must be requested to find out whether cooking was started.
- Starting fine rice, quick rice, congee or keep warm is expected to store the options at the cooker. The button of the cooker may use them afterwards.
- Recipes with an id of 5 or higher are started as temporary ones. They aren't expected to replace a recipe which is stored at the cooker.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 0-1 | Type of the profile (`0110`) | ⊘ never modified |
| 2 | Position at the menu | ✔ `05` (temporary) if the recipe id is 5 or higher |
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `80`: the recipe is stored at the cooker, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ `80` is removed if the recipe id is 5 or higher |
| 8-9 | Duration (hours, minutes) | ✔ |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start. The other bits are the hour at which the meal is ready | ✔ |
| 15 | Bit `80`: auto keep warm. The other bits are the minute at which the meal is ready | ✔ |
| 19 | Taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ fine rice only |
| 131-132 | Checksum, CRC-16/XMODEM of the bytes 0-130 | ✔ corrected if it is wrong |
| Others | Heating curve and unknown values | ⊘ never modified |

A delayed start is a time of day. The clock of the cooker must be correct.

Supported programs (the default duration in brackets). The profiles are made for the 4 liter model:

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | yes |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 (`0004`) | - | no | no | no |
| Cake | 7 (`0007`) | 50-60 min (60) | no | no | no |
| Yogurt | 8 (`0008`) | 360-720 min (480) | no | no | no |
| Steaming | 5 (`0005`) | 10-60 min (10) | yes | yes | no |
| Warm up rice | 11 (`000b`) | 25-35 min (30) | no | yes | no |
| Stewed soup | 6 (`0006`) | 60-240 min (90) | yes | yes | no |
| Brown rice | 9 (`0009`) | 105 min | yes | yes | no |
| Tasty rice | 10 (`000a`) | 70 min | yes | yes | no |

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `set_cancel` ✔

```
→ set_cancel []
```

Stops cooking, keeping warm and a delayed start. `cancel_cooking []` is expected to have the same effect.

### `start_cook` ⊘

```
→ start_cook [2]
← [1]
```

Expected to start a program without any options. The command and the values are taken from the
[chunmi.cooker.normalcd1](../chunmi.cooker.normalcd1/miio.md) and weren't verified at a `chunmi.cooker.normalcd2`.
The integration uses `set_start` because it supports all programs and options.

| Value | Program |
|---|---|
| `1` | Fine rice |
| `2` | Quick rice |
| `3` | Congee |
| `4` | Keep warm |

### `set_menu` ✘

```
→ set_menu ["<profile, 133 bytes hex>"]
```

Stores a profile as favorite. The integration offers programs with a recipe id from 256 as favorite only,
which don't exist at this model.

## Settings

| Command | Parameters | Meaning | Support |
|---|---|---|---|
| `set_interaction` | `["00"]` or `["01"]` | `01`: the display is always on, `00`: it's switched off after some minutes. Reported as `c_led`. It must be verified at a real cooker | ✔ switch display always on |
| `set_setting` | `["00"]` or `["01"]` | Push notifications of the vendor | ⊘ Home Assistant provides notifications on its own |
| `set_taste` | `[value1, value2]` | Taste | ⊘ part of the profile |
| `set_delete` | `[number]` | Deletes a recipe of the menu | ⊘ not useful for Home Assistant |
| `set_factory_reset` | `[]` | Factory reset | ⊘ **dangerous**, won't be implemented |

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

1. **Test at a real device** ([#37](https://github.com/syssi/xiaomi_cooker/issues/37)): state, start, stop and start delay.
2. Verify the values of `finish_status`. It could tell a finished program from a stopped one.
3. Find out the names of the stages (`phase`).
4. Support `set_menu` to change the favorite.
5. Optional: sensors for the lid and the start time.
