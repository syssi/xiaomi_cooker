# chunmi.ihcooker.v1 – miIO commands and their support

This document lists the known commands of the induction cooker and shows how far they are supported by this integration.
The code of the model is located at `devices/chunmi/ihcooker/v1.py`.

**The integration wasn't tested at a real `chunmi.ihcooker.v1` yet.** The example response is taken from
[python-miio#832](https://github.com/rytilahti/python-miio/pull/832). Everything else is the expected behaviour. Please add further responses to
[#29](https://github.com/syssi/xiaomi_cooker/issues/29).

**Heating starts immediately if it's started by Home Assistant.** Never leave the induction cooker unattended.

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `set_func` | Stop, pause and continue heating | ✔ |
| `miIO.info` | Model and firmware versions | ✔ |
| `set_start` | Start a recipe | ✔ |
| `set_menu0`, `set_menu1` | Store or show a recipe | ⊘ `set_start` is used |
| `set_sequence`, `set_delete` | Manage the stored recipes | ⊘ |
| `set_recover`, `set_all_recover` | Probably restore the recipes | ⊘ |
| `cancel_cooking`, `cancel_timing` | Probably stop heating and the timer | ⊘ `set_func` is used |
| `set_wifi_state` | Wi-Fi light | ✔ |
| `get_cook_data` | Unknown | ✘ |
| `get_temp_history` | Temperatures | ⊘ not answered |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, temperature, duration and remaining time | ✔ | |
| Show the recipe | ✔ | Recipe id and name |
| Show the current step | ◐ | Number only |
| Stop heating | ✔ | |
| Show the power level and the target temperature | ✔ | |
| Show the reason of a failure | ✔ | |
| Show the voltage and the temperature of the electronics | ✔ | |
| Start a program and select its duration, power level or target temperature | ✔ | |
| Change the power level or the temperature while heating | ✘ | There is no known command |
| Pause and continue | ✔ | |
| Switch the Wi-Fi light | ✔ | |
| Start delay | ⊘ | Heating must not start unattended |

## Reading

### `get_prop` ◐

```
→ get_prop ["all"]
← ["waiting", "02537465616d2f626f696c000000000002", "0013000000", "0100010000000000", "001b0a04",
   "00000001000000020000000300000004000000050000a4e000000dcc00000000", "00", "0000e60a0017130f00"]
```

There are 8 values in this order. `["all"]` is the only supported parameter.

| # | Name | Example | Meaning | Support |
|---|---|---|---|---|
| 1 | `func` | `waiting` | Operation mode, see below | ✔ sensor mode |
| 2 | `menu` | `0253…0002` | Position at the menu (1 byte), name (GBK) and recipe id (last 4 bytes) | ✔ sensors program, program id and recipe name |
| 3 | `action` | `0013000000` | Current step, see below | ✔ |
| 4 | `t_func` | `0100010000000000` | Times, see below | ✔ |
| 5 | `version` | `001b0a04` | Versions | ⊘ provided by `miIO.info` |
| 6 | `profiles` | `0000000100000002…` | Probably the ids of the stored recipes | ⊘ |
| 7 | `set_wifi_led` | `00` | Wi-Fi light. `01`: stays on while the device is switched off | ✔ switch |
| 8 | `play` | `0000e60a0017130f00` | Measured values, see below | ◐ |

The names of the values 5 to 8 and the meaning of `action` follow
[python-miio#832](https://github.com/rytilahti/python-miio/pull/832).

| `func` | Meaning | Support |
|---|---|---|
| `shutdown` | Switched off | ✔ `Shutdown`, handled as idle |
| `waiting` | Waiting for input | ✔ `Waiting` |
| `running` | Heating | ✔ `Running` |
| `timing` | The timer is running | ✔ `Timing` |
| `pause`, `pause_time` | Paused, without and with a timer | ✔ `Pause`, `PauseTime` |
| `finish` | Finished | ✔ `Finish`, handled as idle |
| `error` | Failure, a missing pot for example | ✔ `Error` and sensor error |
| `set02`, `set03` | Adjusted at the device | ◐ shown as reported |

| `action` | Meaning | Support |
|---|---|---|
| Example | `033814083c`: step 3, 56 °C, power level 20, mode 8, target 60 °C | |
| Byte 0 | Current step of the recipe | ✔ sensor program phase id |
| Byte 1 | Current temperature in °C (`13`: 19 °C) | ✔ sensor temperature |
| Byte 2 | Selected power level | ✔ sensor power level |
| Byte 3 | Mode of the step. Bit `08`: the temperature is controlled | ✔ |
| Byte 4 | Target temperature or limit in °C | ✔ sensor target temperature if it's controlled |
| Single digit | Error number if `func` is `error`, see below | ✔ sensor error |

| `t_func` | Meaning | Support |
|---|---|---|
| Bytes 0-1 | Duration (hours, minutes) | ✔ sensor duration |
| Bytes 2-3 | Remaining time | ✔ sensor remaining |
| Bytes 4-5 | Remaining time of the timer | ✔ sensor remaining if the timer is active |
| Bytes 6-7 | Unknown | ✘ |

| `play` | Meaning | Support |
|---|---|---|
| Byte 0 | Current step of the recipe | ⊘ see `action` |
| Byte 1 | Unknown, `00` | ✘ |
| Byte 2 | Mains voltage (`e6`: 230 V) | ✔ sensor voltage |
| Byte 3 | Current, the unit is unknown | ✘ |
| Byte 4 | Power level | ⊘ see `action` |
| Byte 5 | Temperature of the electronics in °C (`17`: 23 °C) | ✔ sensor electronics temperature |
| Byte 6 | Current temperature in °C | ⊘ see `action` |
| Byte 7 | Second temperature, the meaning is unknown | ✘ |
| Byte 8 | Unknown, `00` | ✘ |

| Error number | Meaning |
|---|---|
| `2` | No pot |
| `3`, `4` | Voltage too high, too low |
| `5` | Device too hot |
| `6` | Pot too hot |
| `7` | Electronics too hot |
| `8` | Temperature sensor of the electronics defective |
| `a` | Temperature sensor of the pot defective |
| `b` | Internal communication failed |
| `c` | Electronics defective |

Other numbers are shown as `Error 9` for example.

### `get_temp_history` ⊘

```
→ get_temp_history []
```

The request isn't expected to be answered, for this reason it's never sent.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.ihcooker.v1", "fw_ver": "…", "mcu_fw_ver": "…", "hw_ver": "ESP8266", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Heating

### `set_func` ✔

```
→ set_func ["end030301"]                      stop
→ set_func ["pause030301"]                    pause heating or the timer
→ set_func ["run030301"]                      continue
← ["ok"]
```

The digits at the end identify the sender and the model. **`ok` is expected even if nothing was changed**, in case of a
failure for example. Please check the device itself.

`pause` is expected to be ignored unless the mode is `running` or `timing`, `run` unless it's `pause` or `pause_time`.
For this reason the integration requests the state before. **Heating continues immediately.** There is no function to change the power level.

### `set_start` ✔

```
→ set_start ["<recipe, 179 bytes hex>"]
← ["ok"]                                      expected
```

**Heating starts immediately without a confirmation at the device.** `ok` is expected even if the cooker is busy and
ignores the command. For this reason the integration requests the state before and shows an error unless the mode is
`waiting`, `shutdown` or `finish`. A wrong checksum is expected to be answered by an error.

The parts of the recipe which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 0-1 | Type of the recipe (`0301`) | ✔ other recipes are rejected |
| 2 | Position at the menu. `09`: not stored | ✔ recipes for the positions 1 to 8 are rejected |
| 3-16 | Name (GBK) | ⊘ never modified |
| 17-20 | Recipe id | ✔ |
| 21 | Flags. `80`: store the recipe, `40`: the start must be confirmed at the device | ⊘ never modified |
| 22-23 | Duration (hours, minutes) | ✔ |
| 24-25 | Longest duration | ✔ |
| 26-27 | Shortest duration | ✔ |
| 38-157 | 15 steps of 8 bytes, see below | ◐ duration, power level and target temperature |
| 177-178 | Checksum, CRC-16/XMODEM of the bytes 0-176 | ✔ |

| Byte of a step | Meaning |
|---|---|
| 0 | Mode. `00`: fixed power level, `1a`: heat up, `08`: hold the temperature |
| 1-2 | Bit `80` and hours, minutes |
| 3 | Temperature in °C at which the next step begins |
| 4 | Target temperature or limit in °C |
| 5 | Power level (0-99) |
| 6-7 | Unknown |

The format follows [python-miio#832](https://github.com/rytilahti/python-miio/pull/832). Supported programs:

| Program | Recipe id | Heating | Duration (default) |
|---|---|---|---|
| Simmer | 65281 | 90 °C | 1-240 min (60) |
| Keep warm | 65282 | 60 °C | 1-240 min (60) |
| Low heat | 65283 | Power level 20, up to 200 °C | 1-60 min (30) |
| Medium heat | 65284 | Power level 50, up to 200 °C | 1-60 min (20) |
| High heat | 65285 | Power level 80, up to 200 °C | 1-60 min (10) |

The power level (1-99) of the programs low, medium and high heat and the target temperature (40-190 °C) of the programs
simmer and keep warm can be changed before the start.

A start delay is omitted intentionally: heating must not start unattended. Other recipes can be started by the service
`xiaomi_miio_cooker.start`.

### `set_wifi_state` ✔

```
→ set_wifi_state ["030101"]
← ["ok"]                                      expected
```

The last two digits are the state: `01` keeps the Wi-Fi light on while the device is switched off, `00` doesn't. The
digits in front of it identify the model. The connection isn't affected.

### `set_menu1` ⊘

```
→ set_menu1 ["<recipe, 179 bytes hex>"]
```

Shows a recipe at the device if the flag `40` is set. Heating starts as soon as it's confirmed at the device.
`set_menu0` stores a recipe without showing it.

### Other commands ⊘

The recipes are managed at the device: `set_sequence`, `set_delete`, `set_recover` and `set_all_recover`
aren't useful for Home Assistant. `set_factory_reset` is **dangerous** and won't be implemented.

## Wi-Fi module ⊘

These commands are answered by the Wi-Fi module and aren't specific to this device. The responses were recorded at a `chunmi.cooker.normal2`.

| Command | Example response | Reason |
|---|---|---|
| `miIO.wifi_assoc_state` | `{"state": "ONLINE", "auth_fail_count": 0, "conn_succes_count": 1, "conn_fail_count": 0, "dhcp_fail_count": 0}` | Diagnosis of the Wi-Fi connection only |
| `miIO.get_ota_state` | `["idle"]` | Updates are left to the vendor |
| `miIO.get_ota_progress` | `101` | See above |
| `miIO.ota`, `miIO.ota_install` | | **Dangerous:** installs firmware |
| `miIO.config_router` | | Changes the Wi-Fi network, the device may become unreachable |
| `miIO.restore` | | **Dangerous:** deletes the Wi-Fi configuration |
| `miIO.reboot` | | Not needed |
| `update_fw`, `MIIO_*` | | **Never send them.** Internal communication between the Wi-Fi module and the microcontroller |

## To do

1. **Test at a real device** ([#29](https://github.com/syssi/xiaomi_cooker/issues/29)): start each program with a pot of water, stop while heating, with a timer, paused and after a failure. Pause and continue.
2. Add example responses to this document while the device is heating and in case of a failure.
3. Find out the unit of the current and the meaning of the second temperature.
