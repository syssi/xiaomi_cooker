# imibar.cooker.mbihr3 – miIO commands and their support

This document lists the known commands of the cooking robot and shows how far they are supported by this integration.
The code of the model is located at `devices/imibar/cooker/mbihr3.py`. The protocol is different from the ones of the
other models.

**Nothing was verified at a real `imibar.cooker.mbihr3` yet.** The commands and responses are the expected ones, the examples weren't
recorded at a device. Please add the responses of a real device to
[#39](https://github.com/syssi/xiaomi_cooker/issues/39). **Never publish the token of your device.**

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State | ◐ |
| `Set_Off` | Stop the current process | ✔ |
| `miIO.info` | Model and firmware versions | ✔ |
| `Set_StartR` | Cook rice or porridge | ✘ |
| `Set_StartC` | Start another program | ✘ |
| `Set_Clean` | Start cleaning | ✘ |
| `Set_Empty` | Empty the rice box | ⊘ must be attended |
| `Set_Remind` | Confirm a reminder | ✘ |
| `Set_Save` | Store the defaults of the rice programs | ⊘ |
| `Set_Check` | Unknown | ⊘ |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, the current step, the program and the remaining time | ✔ | |
| Show the duration | ◐ | Programs without rice only |
| Show the variety of the rice | ◐ | Number only |
| Stop the current process | ✔ | An error is shown if the cooker refuses to stop |
| Start a program | ✘ | The device doesn't use the cooking profiles of the other cookers |
| Show the remaining rice, reminders and the error number | ✔ | |
| Temperature, taste, favorite, device settings | ✘ | Not reported by the device |

## Encoding of the numbers

Each number is a single character: `0` to `9` are followed by the next characters of the ASCII table, `:` is 10, `;`
is 11, `<` is 12 and so on. There are two exceptions: `*` is 44 and `+` is 48. The highest number is 59.

## Reading

### `get_prop` ◐

```
→ get_prop []
← ["1", "0", "0", "0", "0", "?", "0", "0", "0", "0", "0", "0", "0", "6", "1", "3", "0", "0", "1", "1", "0"]
```

All 21 values are reported in this order. The names aren't sent.

| # | Name | Meaning | Support |
|---|---|---|---|
| 1 | `Rice_Cook` | `1`: rice program, otherwise another program | ✔ |
| 2 | `State` | Current step, see below | ✔ sensors mode, program phase and program phase id |
| 3 | `Allow` | `1`: the start is delayed | ✘ |
| 4, 5 | `Time_Ph`, `Time_Pm` | Hour and minute of the delayed start | ✘ |
| 6 | `Remain` | Remaining rice of the box in steps of 5 percent (`?`: 75 %) | ✔ sensor remaining rice |
| 7 | `Remind` | Number of a reminder, `0` if there is none. See below | ✔ sensor reminder |
| 8, 9 | `Time_Th`, `Time_Tm` | Probably the total time in hours and minutes | ✘ |
| 10, 11 | `Time_Rh`, `Time_Rm` | Remaining hours and minutes | ✔ sensor remaining |
| 12, 13 | `Time_Wh`, `Time_Wm` | Probably the time of keeping warm in hours and minutes | ✘ |
| 14 | `Palate` | Rice program | ✔ sensors program and program id |
| 15 | `Seed` | Variety of the rice | ✔ sensor rice id |
| 16 | `Size` | Number of bowls | ✘ |
| 17 | `Grain` | Additional grain, `0` if there is none | ✘ |
| 18 | `Cup` | Cups of the additional grain | ✘ |
| 19 | `Cook` | Other program | ✔ sensors program and program id |
| 20 | `Time_S` | Duration of the other program in minutes, hours if it's soup | ✔ sensor duration |
| 21 | `Error` | Error number, `0` if there is none. The meaning is unknown | ✔ sensor error |

The reminders weren't verified at a real device:

| Reminder | Meaning |
|---|---|
| `1` | The cooker is resetting |
| `2` | The pot is missing |
| `3` | The lid must be closed |
| `4` | The pot must be emptied |
| `5` | The ingredients of the claypot rice can be added |
| `6` | The water boils, the ingredients can be added |
| `7` | The rice must be refilled |
| `8` | There was a power failure |
| `9`, `10` | The water supply or the drain must be checked |
| `11` | Canceled but there is rice in the pot already |
| `12`, `13` | The ingredients of the (baby) porridge can be added |
| `14` | The rice box is empty |
| `15` | The rice tastes best within two hours |

| `State` | Character | Meaning | Mode |
|---|---|---|---|
| 0 | `0` | Idle | ✔ `Waiting` |
| 1 | `1` | Waiting for the delayed start | ✔ `PreCook` |
| 2 | `2` | Adding rice | ✔ `Running` |
| 3 | `3` | Washing rice | ✔ `Running` |
| 4 | `4` | Cooking | ✔ `Running` |
| 5 | `5` | Adding water | ✔ `Running` |
| 6 | `6` | Heating over a slow fire | ✔ `Running` |
| 7 | `7` | Boiling at full load | ✔ `Running` |
| 8 | `8` | Braising rice | ✔ `Running` |
| 9 | `9` | Keeping warm | ✔ `AutoKeepWarm` |
| 10 | `:` | Cleaning | ✔ `Cleaning` |
| 11 | `;` | Disinfecting | ✔ `Disinfecting` |
| 12 | `<` | Emptying the rice box | ✔ `EmptyingRiceBox` |

The numbers of `Palate` and `Cook` overlap. For this reason the integration adds 100 to the number of the other programs:

| Program id | Program |
|---|---|
| 1 | Porridge |
| 2 | Thick porridge |
| 3 | Baby porridge |
| 4 | Cantonese porridge |
| 5, 7 | Unknown, shown as `Recipe 5` and `Recipe 7` |
| 6 | Sweet rice |
| 8 | Claypot rice |
| 9 | Quick rice |
| 101 | Soup |
| 102 | Steamed buns |
| 103 | Steamed dumplings |
| 104 | Steamed fish |
| 105 | Steamed pork ribs |
| 106 | Steamed sweet potatoes |
| 107 | Steamed corn |
| 108 | Rice dumplings |
| 109 | Dumplings |
| 110 | Noodles |
| 111 | Rice noodles |
| 112 | Cake |
| 113 | Warm up rice |
| 114 | Keep warm |

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "imibar.cooker.mbihr3", "fw_ver": "…", "mcu_fw_ver": "…", "hw_ver": "ESP8266", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Commands

### `Set_Off` ✔

```
→ Set_Off ["1"]
← ["0", "0"]
```

Stops cooking, a delayed start and cleaning. The response consists of the state and a number:

| Number | Meaning | Support |
|---|---|---|
| `0` | Stopped | ✔ |
| `;` (11) | Stopped, there is rice in the pot already | ✔ |
| Others | Refused | ✔ shown as error |

### `Set_StartR`, `Set_StartC` ✘

```
→ Set_StartR [Palate, Seed, Size, Grain, Cup, Allow, hour, minute, wash]
→ Set_StartC [Allow, hour, minute, Cook, Time_S]
```

`Set_StartR` starts a rice program, `Set_StartC` another one. The start is delayed if `Allow` is `1`. The response is
expected to be the same as the one of `Set_Off`. Both don't match the programs of the integration, which are based on a
cooking profile, and should be implemented only if somebody is able to test them.

### Other commands

| Command | Parameters | Meaning | Support |
|---|---|---|---|
| `Set_Clean` | `["1"]` | Starts cleaning | ✘ |
| `Set_Remind` | `["1"]` | Confirms the reminder shown by `Remind` | ✘ |
| `Set_Empty` | `["1"]` | Empties the rice box | ⊘ somebody must be at the device |
| `Set_Save` | 6 values | Stores the defaults of the rice programs | ⊘ not useful for Home Assistant |
| `Set_Check` | `[]` | Unknown | ⊘ |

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

1. **Test at a real device** ([#39](https://github.com/syssi/xiaomi_cooker/issues/39)): `get_prop []` in each mode, `Set_Off` while cooking, cleaning and waiting.
2. Replace the example of this document by the ones of the device.
3. Optional: buttons to start a program or cleaning.
