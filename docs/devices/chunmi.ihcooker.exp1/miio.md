# chunmi.ihcooker.exp1 – miIO commands and their support

This document lists the known commands of the induction cooker and shows how far they are supported by this integration.
The code of the model is located at `devices/chunmi/ihcooker/exp1.py`.

**The integration wasn't tested at a real `chunmi.ihcooker.exp1` yet.** The example responses were posted at
[#26](https://github.com/syssi/xiaomi_cooker/issues/26) (firmware `1.3.6`), stopping by `set_func` was confirmed there too. Everything else is the expected behaviour. Please add further responses to
[#26](https://github.com/syssi/xiaomi_cooker/issues/26).

**Heating can't be started by Home Assistant. This is intended:** an unattended induction cooker is dangerous.

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `set_func` | Stop heating | ✔ |
| `miIO.info` | Model and firmware versions | ✔ |
| `set_start` | Start a recipe | ⊘ dangerous |
| `set_menu` | Store or select a recipe | ⊘ |
| `set_sequence`, `set_delete` | Manage the stored recipes | ⊘ |
| `set_recover`, `set_all_recover` | Probably restore the recipes | ⊘ |
| `cancel_cooking`, `cancel_timing` | Probably stop heating and the timer | ⊘ `set_func` is used |
| `set_wifi_state` | Probably the Wi-Fi light | ⊘ |
| `get_cook_data` | Unknown | ✘ |
| `get_temp_history` | Temperatures | ⊘ not answered |
| `set_factory_reset` | Factory reset | ⊘ dangerous |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, temperature, duration and remaining time | ✔ | |
| Show the recipe | ✔ | Id and name |
| Show the current step | ◐ | Number only |
| Show the reason of a failure | ✔ | Sensor error |
| Stop heating | ✔ | |
| Show the power level and the target temperature | ✔ | |
| Start heating, change the power level | ⊘ | Dangerous |

## Reading

### `get_prop` ◐

```
→ get_prop ["all"]
← ["shutdown", "010000000000000000000000000000000000000000000000000000000000000000", "0013000000", "0100000000000000",
   "000d1404", "000000010000000200000003000000040000000500004e6d0000000000000000", "01", "0000f00a0019131300"]
```

There are 8 values in this order. `["all"]` is the only supported parameter.

| # | Name | Example | Meaning | Support |
|---|---|---|---|---|
| 1 | `func` | `shutdown` | Operation mode, see below | ✔ sensor mode |
| 2 | `menu` | `0100…0000` | Position at the menu (1 byte), name (GBK) and recipe id (last 4 bytes) | ✔ sensors program, program id and recipe name |
| 3 | `action` | `0013000000` | Current step, see below | ◐ |
| 4 | `t_func` | `0100000000000000` | Times, see below | ✔ |
| 5 | `version` | `000d1404` | Versions | ⊘ provided by `miIO.info` |
| 6 | `profiles` | `0000000100000002…` | Probably the ids of the stored recipes | ⊘ |
| 7 | `set_wifi_led` | `01` | Probably the setting of the Wi-Fi light | ⊘ |
| 8 | `play` | `0000f00a0019131300` | Live values, for example the current power level. The meaning is partly unknown | ✘ |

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
| Byte 4 | Target temperature in °C | ✔ sensor target temperature |
| Single digit | Error number if `func` is `error`. The meaning is expected to be the same as for the [chunmi.ihcooker.v1](../chunmi.ihcooker.v1/miio.md) | ✔ sensor error |

| `t_func` | Meaning | Support |
|---|---|---|
| Bytes 0-1 | Duration (hours, minutes) | ✔ sensor duration |
| Bytes 2-3 | Remaining time | ✔ sensor remaining |
| Bytes 4-5 | Remaining time of the timer | ✔ sensor remaining if the timer is active |
| Bytes 6-7 | Unknown | ✘ |

### `get_temp_history` ⊘

```
→ get_temp_history []
```

The request timed out at a real device, for this reason it's never sent.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.ihcooker.exp1", "fw_ver": "…", "mcu_fw_ver": "…", "hw_ver": "ESP8266", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Heating

### `set_func` ✔

```
→ set_func ["end02"]
← ["ok"]
```

Stops heating. The number at the end is meant for the vendor's cloud. **`ok` is expected even if nothing was stopped**, in case of a
failure for example. Please check the device itself.

### `set_start` ⊘

```
→ set_start ["<recipe, 179 bytes hex>"]
```

Starts heating immediately. It's omitted intentionally and rejected by the service `xiaomi_miio_cooker.start` too.

### Other commands ⊘

The recipes are managed at the device: `set_menu`, `set_sequence`, `set_delete`, `set_recover` and `set_all_recover`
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

1. **Test at a real device** ([#26](https://github.com/syssi/xiaomi_cooker/issues/26)): stop while heating, with a timer, paused and after a failure.
2. Add example responses to this document while the device is heating and in case of a failure.
