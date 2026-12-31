# chunmi.pre_cooker.eh1 – miIO commands and their support

This document lists the known commands of the electric pressure cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/chunmi/pre_cooker/eh1.py`.

**The integration wasn't tested at a real `chunmi.pre_cooker.eh1` yet.** The errors shown below were posted at
[#16](https://github.com/syssi/xiaomi_cooker/issues/16) (firmware `2.0.7_0018`). The responses which are marked as
recorded were reported by users of real devices, everything else is the expected behaviour. Please add the responses of a real device to this issue.

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `set_start` | Start a cooking profile | ◐ provided programs only |
| `cancel_cooking` | Stop heating | ✔ |
| `miIO.info` | Model and firmware version | ✔ |
| `set_menu` | Store a recipe as favorite | ✘ |
| `set_info` | Keep the display switched on | ◐ |
| `set_delete` | Delete a recipe | ⊘ |
| `get_inspection_data` | Probably used by the manufacturer only | ⊘ |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, stage, duration and temperature | ✔ | |
| Show the remaining time | ◐ | Unknown while the cooker waits for a delayed start |
| Start and stop a program | ✔ | The lid must be locked and there must not be any pressure left |
| Duration, auto keep warm | ✔ | If supported by the program |
| Start delay | ⊘ | The clock of the cooker can't be verified |
| Show the pressure and the state of the lid | ✔ | Used to protect the start, too |
| Show the reason of a failure | ✔ | Sensor error |
| Keep the display switched on | ✔ | Switch display always on, the cooker must be idle |
| Taste, favorite | ✘ | |

## Reading

### `get_prop` ◐

```
→ get_prop ["status"]
← [1]
→ get_prop ["status", "phase", "menu", …]
← [1]                                         recorded: the first property is answered only
→ get_prop ["all"]
← []                                          recorded, the same applies to unknown names
```

The cooker must be asked for each property separately. The integration requests the used properties only.

Recorded state of an idle cooker with an open lid: `status` `10`, `phase` `0`, `temp` `24`, `kpa` `0`, `c_lock` `2`,
`c_status` `1`, `version` `18`, `e_code` `0`, `en_warm` `255`, `c_push` `127`.

| Name | Meaning | Support |
|---|---|---|
| `status` | Operation mode, see below | ✔ sensor mode |
| `menu` | Two bytes, name (GBK, 14 bytes), recipe id (4 bytes) and further values, hex | ✔ sensor program, the name isn't used |
| `s_cook1` | Cooking stage, see below | ✔ sensors program phase and program phase id |
| `t_left` | Remaining seconds | ✔ sensor remaining |
| `t_cook` | Duration in minutes | ✔ sensor duration |
| `taste` | Taste | ✔ sensor taste |
| `temp` | Current temperature in °C | ✔ sensor temperature |
| `kpa` | Pressure in kPa | ✔ sensor pressure, mode `pressurized` and protection of the start |
| `c_lock` | `1`: the lid is locked | ✔ binary sensor lid lock and protection of the start |
| `c_status` | `2`: the lid is closed | ✔ binary sensor lid and protection of the start |
| `favs` | Recipe ids of the favorites | ✘ diagnostics only |
| `t_pre` | Time of day at which the meal is ready if the start is delayed | ✘ |
| `t_kw` | Time of keeping warm | ✘ |
| `akw` | Auto keep warm | ✘ |
| `e_code` | Error number, `0` if there is none. See below | ✔ sensor error |
| `setting` | Value of `set_info` | ✔ switch display always on |
| `c_push` | Push notifications of the vendor | ⊘ |
| `version` | Firmware version | ⊘ provided by `miIO.info` |
| `phase`, `c_enable`, `c_phase`, `s_cook2`, `s_cook3`, `t_start`, `t_finish`, `t_ccook`, `t_pre1` to `t_pre8`, `en_warm`, `e_press`, `cookPhase`, `profile` | Unknown | ⊘ |

Expected error numbers: `9` and `10` if the temperature sensor of the lid or of the pot is defective, `11` if the internal
communication failed. Other numbers are shown as `Error 2` for example.

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting`, `pressurized` if there is pressure left |
| `2` | Cooking | ✔ `running` |
| `3` | Keeping warm | ✔ `auto_keep_warm` |
| `4` | Waiting for the delayed start | ✔ `pre_cook` |
| `6`, `8` | Operated by its buttons | ◐ handled as idle, shown as unknown |
| `9` | Cooking is finished, must be confirmed | ✔ `finished`, handled as idle |
| `10` | The lid isn't locked, must be confirmed | ✔ `lid_unlocked`, handled as idle |

| `s_cook1` | Stage |
|---|---|
| `1` | Heat up |
| `2` | Wait for the lid to be locked |
| `3` | Build up pressure |
| `4` | Hold pressure |
| `5` | Release pressure |
| `6` | Keep warm |
| `7` | Cooking finished |
| `8` | Release pressure to open the lid |
| `9` | Wait for the lid to be opened |
| `10` | Add ingredients |
| `11` | Wait to be continued |

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.pre_cooker.eh1", "fw_ver": "…", "hw_ver": "esp32", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ◐

```
→ set_start ["<name, 14 bytes hex>,,,<profile, 176 bytes hex>"]
← [1]
```

The cooker expects the name of the recipe (GBK) in front of the profile. A single string is sent instead of two
parameters because python-miio would add a space between them, which isn't expected to work. An error is shown if the
response isn't `1`.

Recorded: Two separate parameters were answered by `[4]`. The profile isn't accepted in this case. An accepted start was
answered by `[1]`. After 12 seconds the cooker reported `status` `2`, `t_left` `2100` and a `menu` which starts with
`0103` followed by the name of the recipe.

**Safety:** the cooker isn't expected to check the lid and the pressure on its own if it's started remotely. For this
reason the integration requests the state directly before and starts only if

- the cooker is idle (`status` `1`) and `kpa` is `0`,
- the lid is closed (`c_status` `2`) and locked (`c_lock` `1`),
- the profile is one of the provided programs. The profiles of the `chunmi.cooker.eh1` have the same length and checksum but must not be used to cook under pressure.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 3-6 | Recipe id | ✔ |
| 7 | Flags. `20`: auto keep warm is possible | ✔ |
| 8-9 | Duration (hours, minutes) | ⊘ calculated from the time the pressure is held |
| 10-11 | Longest duration | ✔ |
| 12-13 | Shortest duration | ✔ |
| 14 | Bit `80`: delayed start | ⊘ never used |
| 15 | Bit `80`: auto keep warm | ✔ |
| 75, 85, 95 | Time the pressure is held per phase. `ff`: adjustable, stored at the bytes 156-164 per taste | ✔ |
| 150 | Taste | ◐ can't be selected |
| 174-175 | Checksum, CRC-16/XMODEM of the bytes 0-173 | ✔ |
| Others | Temperature and pressure | ⊘ never modified |

Supported programs. The duration is the time the pressure is held (the default in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 5 (`0005`) | 6-25 min (15) | no | yes | no |
| Congee | 6 (`0006`) | 10-60 min (17) | no | yes | no |
| Poultry | 1 (`0001`) | 10-60 min (15) | no | yes | no |
| Beef and lamb | 2 (`0002`) | 15-60 min (35) | no | yes | no |
| Pork | 3 (`0003`) | 15-60 min (25) | no | yes | no |
| Beans and tendons | 4 (`0004`) | 15-60 min (40) | no | yes | no |
| Stewed soup | 7 (`0007`) | 10-60 min (30) | no | yes | no |
| Keep warm | 8 (`0008`) | - | no | no | no |
| Warm up rice | 10 (`000a`) | 3 min | no | yes | no |
| Reheat | 11 (`000b`) | 8 min | no | yes | no |

Profiles of your own are rejected for safety reasons.

### `cancel_cooking` ✔

```
→ cancel_cooking []
← [1]                                         recorded, `status` is `1` afterwards
```

Switches the heating off in every stage. **The pot is still under pressure afterwards.** An error is expected as
response if the cooker reports `status` `9` or `10`, it's ignored if the cooker is idle afterwards.

### `set_menu` ✘

```
→ set_menu ["<name>", "<profile>", bell]
```

Stores a recipe as favorite without starting it.

## Settings

### `set_info` ◐

```
→ set_info ["02"]
```

Stores a single byte (two hex digits) which is reported as decimal number by the property `setting`. It's changed only
while the cooker is idle. The command is confirmed but ignored otherwise.

| Flag | Meaning | Support |
|---|---|---|
| `0x01` | Disables the hint to add ingredients | ✘ retained |
| `0x02` | The display is always on instead of being switched off after some minutes | ✔ switch display always on |
| `0x04` | Disables the push notifications of the vendor | ⊘ retained |

All flags are written at once. The integration retains the other ones.

### Other commands ⊘

| Command | Meaning | Support |
|---|---|---|
| `set_delete` | Deletes a recipe | ⊘ not useful for Home Assistant |
| `set_factory_reset` | Factory reset | ⊘ **dangerous**, won't be implemented |

## Not supported by this model ⊘

```
→ get_temp_history []
← {"code": -9999, "message": "user ack timeout"}       recorded
→ get_cook_data []
← {"code": -9999, "message": "user ack timeout"}       recorded
```

`get_step_cookdata` isn't answered (recorded). It was listed together with `set_open_bell`, `set_fire` and `set_wifi_state` at
[#16](https://github.com/syssi/xiaomi_cooker/issues/16) but none of them is expected to be known by this model.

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

1. **Test at a real device** ([#16](https://github.com/syssi/xiaomi_cooker/issues/16)) with water only at first: state, lid, pressure, start and stop.
2. Add further example responses of the device to this document, `menu` and the state while cooking for example.
3. Optional: support the start delay as soon as the clock can be verified.
