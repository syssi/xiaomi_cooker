# chunmi.cooker.press1 – miIO commands and their support

This document lists the known commands of the cooker and shows how far they are supported by this integration. The
code of the model is located at `devices/chunmi/cooker/press1.py`, the protocol is shared with the other `normal` and
`press` models and implemented at `devices/chunmi/cooker/classic.py`.

**The commands weren't verified one by one at this model.** The first response of `get_prop` was posted at
[#1](https://github.com/syssi/xiaomi_cooker/issues/1) (firmware `1.4.0`, microcontroller `0038`).
Unless stated otherwise the other example responses were recorded at a `chunmi.cooker.normal2` (firmware `1.2.8`, microcontroller `0026`), which uses the same protocol. Please open an
issue if your cooker responds differently.

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Overview

| Command | Purpose | Support |
|---|---|---|
| `get_prop` | State, favorite and device settings | ◐ |
| `get_temp_history` | Temperatures of the current cooking process | ✔ |
| `set_start` | Start a cooking profile | ✔ |
| `set_func` | Stop cooking | ✔ |
| `set_menu` | Store a profile as favorite | ✔ |
| `set_interaction` | Change the display and lid settings | ◐ |
| `miIO.info` | Model and firmware versions | ✔ |
| `get_cook_data` | Unknown data, probably of the cooking process | ✘ |
| `miIO.*` (except `miIO.info`) | Wi-Fi, updates, reset | ⊘ |

What a user can do:

| Function | Support | Remark |
|---|---|---|
| Show the mode, program, remaining time, duration, temperature and stage | ◐ | The temperature may be unknown, see [get_prop](#get_prop-) |
| Start and stop a program | ✔ | |
| Duration, start delay, taste, auto keep warm | ✔ | If supported by the program |
| Show and change the favorite | ✔ | |
| Display timeout, display always on, delayed lid warning, lid timeout, lid warning time | ✔ | |
| Synchronize the clock | ✘ | No command is known |
| Turn the lid warning on or off | ✘ | The current value is retained, see [set_interaction](#set_interaction-) |
| Show the start time | ✘ | Reported by `get_prop`, see [temp](#temp) |

## Reading

### `get_prop` ◐

```
→ get_prop ["all"]
← ["waiting", "0001", "null", "34", "60", "-1", "60", "1c0f", "05040f", "00010026", "021e",
   "0b00ffffffff011effff011e"]                                                                       press1
← ["waiting", "0001", "1100006400", "0c1b12370c1b", "60", "0", "60", "060d", "050415", "0003001a", "0104",
   "ffffffffffff011effff010a00004448"]                                                               normal2
```

There are always 12 values in this order. Names of single properties aren't supported: the `press1` returns all values if it's asked for `favorite` for example.

| # | Name | Example | Meaning | Support |
|---|---|---|---|---|
| 1 | `func` | `waiting` | Operation mode, see below | ✔ sensor mode |
| 2 | `menu` | `0001` | Recipe id of the selected program, hex | ✔ sensor program |
| 3 | `stage` | `01000064ff` | Cooking stage, see below | ◐ |
| 4 | `temp` | `29` | Temperature or start time, see below | ◐ |
| 5 | `t_func` | `58` | Remaining minutes while cooking, elapsed minutes while keeping warm, the current time in minutes since midnight while waiting for a delayed start and the duration of the selected program otherwise | ✔ sensor remaining |
| 6 | `t_precook` | `1009` | Time at which the meal is ready in minutes since midnight (`1009`: 16:49), `-1` or `0` if there is none | ✔ sensor remaining |
| 7 | `t_cook` | `60` | Cooking duration in minutes | ✔ sensor duration |
| 8 | `setting` | `060d` | Flags of the device settings, see below | ◐ |
| 9 | `delay` | `050415` | Times of the device settings, see below | ✔ |
| 10 | `version` | `0003001a` | Hardware version and version of the microcontroller at the last two bytes (`001a`: 26, `0026` at the `press1`: 38) | ⊘ provided by `miIO.info` |
| 11 | `favorite` | `0104` | Recipe id of the favorite, hex | ✔ sensors and select favorite |
| 12 | `custom` | `0b00ffffffff011effff011e` | Shorter (12 bytes) than the one of the `normal2`. The `normal2` provides the current temperature at byte 14, a shorter value isn't evaluated | ◐ sensor temperature |

More examples:

```
Cooking:       ["running", "0001", "01000042ff", "0c1a0c20", "58", "-1", "60", "0204", "050415", "0003001a", "0100", …]
Keeping warm:  ["autokeepwarm", "0103", "1001000000", "0b1a10270b1a", "0", "1009", "10", "020c", "050415", …]
Idle:          ["waiting", "0001", "null", "29", "60", "-1", "60", "0204", "050415", "0003001a", "0100", …]
```

#### func

| Value | Meaning | Support |
|---|---|---|
| `waiting` | Idle | ✔ `waiting` |
| `running` | Cooking | ✔ `running` |
| `precook` | Waiting for the delayed start | ✔ `pre_cook` |
| `autokeepwarm` | Keeping warm | ✔ `auto_keep_warm` |
| `set01`, `set02`, `set03` | The clock, the start time or the duration is adjusted at the cooker | ✔ `adjusting`, handled as idle |

#### stage

| Value | Meaning | Support |
|---|---|---|
| `null` | No cooking process since the cooker was switched on | ✔ |
| 5 bytes, `01000064ff` for example | Stage (byte 0), rice id (bytes 1-2), taste (byte 3, `0` to `2` expected) and an unknown byte | ✔ sensors program phase, program phase id, rice id and taste |
| `precook`, `cooktime`, `clocktime` | Text while the cooker waits or is adjusted | ⊘ same information as `func` |

The stages 0 to 7, 10 and 16 (keep warm) were observed one after another at a `normal2`, 17 after cooking was stopped.
The program steaming consists of the stages 0, 3, 8 (steaming) and 17.

#### temp

| Value | Meaning | Support |
|---|---|---|
| `29` | Current temperature if the cooker is idle | ✔ |
| `0c1a0c20` | Month, day, hour and minute of the start (26 December, 12:32) while cooking | ✘ |
| `0c1b12370c1b` | Same, followed by another month and day, while keeping warm and afterwards | ✘ |

The temperature is taken from `get_temp_history` or `custom` if this property contains a time.

#### setting and delay

| Property | Byte | Meaning | Support |
|---|---|---|---|
| `setting` | 0, bit `02` | Display always on | ✔ switch |
| `setting` | 0, bit `08` | Lid warning | ◐ retained but not shown |
| `setting` | 0, bit `10` | Delayed lid warning | ✔ switch |
| `setting` | 0, other bits | Unknown | ✘ |
| `setting` | 1 | Unknown | ✘ |
| `delay` | 0 | Display timeout in minutes (`05`: 5) | ✔ number |
| `delay` | 1 | Lid open timeout in minutes (`04`: 4) | ✔ number |
| `delay` | 2 | Lid warning time in seconds (`15`: 21) | ✔ number |

### `get_temp_history` ✔

```
→ get_temp_history []
← ["161515161c242a3031302f2eaa2f2f2e2f"]      while cooking (beginning of an example of python-miio)
← ["0"]                                       idle
```

There is a byte per temperature in °C. `aa` marks the beginning of the next cooking stage, it isn't a temperature. The
response is empty as long as there are no values. The integration requests the history while cooking and keeping warm
and uses the last value only.

### `get_cook_data` ✘

```
→ get_cook_data []
← ["2626002f2a050a3d3e0f0a685c020e5861020259640503586401025a650d035a6500ff5a6500004f610800008800"]
```

46 bytes, recorded after a cooking process with fine rice. The meaning is unknown. This model is expected to report 25 bytes.

### `miIO.info` ✔

```
→ miIO.info []
← {"model": "chunmi.cooker.press1", "fw_ver": "…", "mcu_fw_ver": "…", "hw_ver": "ESP8266", "mac": "…", "token": "…", …}
```

Used to detect the model and to show the MAC address and the firmware version. **The response contains the token,
remove it before you publish the response.**

## Cooking

### `set_start` ✔

```
→ set_start ["<profile, 114 bytes hex>"]
← [1]
```

- The response is expected to be the same even if the checksum is wrong or the cooker is already cooking. The state must be requested to find out whether cooking was started.
- The integration waits at least 3 seconds between start and stop: a `normal2` confirmed the stop command but continued to cook if it was sent earlier.
- The profiles are shorter than the ones of the `normal` models. A profile with 121 bytes isn't expected to be answered.

The parts of the profile which are used by the integration:

| Byte | Meaning | Support |
|---|---|---|
| 0-1 | Recipe id | ✔ |
| 2 | Flags. `80`: favorite, `40`: the start can be delayed, `20`: auto keep warm is possible | ✔ |
| 3-4 | Duration (hours, minutes) | ✔ |
| 5-6 | Longest duration. Rice programs: type of the rice | ◐ the type of the rice can't be selected |
| 7-8 | Shortest duration. Rice programs: byte 7 is the taste. `0`: soft, `1`: moderate, `2`: rigid | ✔ |
| 9 | Bit `80`: delayed start. The other bits are the hour at which the meal is ready | ✔ |
| 10 | Bit `80`: auto keep warm. The other bits are the minute at which the meal is ready | ✔ |
| 11-111 | Heating curve | ⊘ never modified |
| 112-113 | Checksum, CRC-16/XMODEM of the bytes 0-111 | ✔ |

A delayed start is a time of day. The clock of the cooker must be correct.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | yes |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 (`0004`) | 1-1440 min (1440) | no | no | no |
| Cake | 256 (`0100`) | 50-60 min (50) | no | no | no |
| Yogurt | 257 (`0101`) | 360-720 min (480) | no | no | no |
| Steaming | 259 (`0103`) | 10-60 min (30) | yes | yes | no |
| Warm up rice | 258 (`0102`) | 25-35 min (30) | yes | yes | no |
| Tasty rice | 260 (`0104`) | 75 min | yes | yes | no |
| Extra quick rice | 261 (`0105`) | 30 min | yes | yes | no |
| Stewed soup | 1615 (`064f`) | 60-240 min (60) | yes | yes | no |

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

### `set_func` ✔

```
→ set_func ["end"]
← [1]
```

Stops cooking, keeping warm and a delayed start.

| Parameter | Meaning | Support |
|---|---|---|
| `end02` | Stop, sent to microcontrollers with version `0039` or later. Former ones aren't expected to answer it | ✔ |
| `end` | Stop, sent to former versions and if the version is unknown | ✔ |
| `end04` and other numbers | Same as `end02` | ⊘ |
| `nowarn`, `ack` | Confirm a warning at other models | ⊘ no effect expected at this model |

### `set_menu` ✔

```
→ set_menu ["<profile, 114 bytes hex>"]
← [1]
```

Stores a profile as favorite. Cooking isn't started. The integration sets the favorite flag of the profile
(byte 2, `80`) and sends the command only while the cooker is idle.

## Settings

### `set_interaction` ◐

```
→ set_interaction ["1,5,4,15"]
← [1]
```

A single string with four hex values. All of them are written at once: the integration reads the current settings
first and changes a single value. The ranges are the ones of the `normal2`.

| Position | Meaning | Range | Support |
|---|---|---|---|
| 1 | Flags. `1`: display always on, `2`: lid warning, `4`: delayed lid warning. They differ from the ones of `get_prop` | 0-7 | ◐ the lid warning is retained but can't be changed |
| 2 | Display timeout in minutes | `5`-`a` (5-10) | ✔ |
| 3 | Lid open timeout in minutes | `2`-`a` (2-10) | ✔ |
| 4 | Lid warning time in seconds | `f`-`78` (15-120) | ✔ |

## Wi-Fi module ⊘

These commands are answered by the Wi-Fi module and aren't specific to cookers.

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

## Not expected to be supported by this model ⊘

These commands belong to related models: `set_cancel`, `set_cookmenu`, `set_cookstart`, `get_setting`, `set_setting`, `set_factory_reset`, `set_taste`, `set_precook`, `set_cooktime`, `set_clocktime`, `set_autotemp`, `set_precookled`. The taste, the duration, the start delay and
auto keep warm are part of the profile instead.

`get_prop` with the names `status`, `phase`, `t_left`, `t_pre`, `c_led`, `taste`, `mylove` or `e_code` belongs to other
models too. Use `get_prop ["all"]`.

## Events ⊘

The cooker reports events to the vendor's cloud only, they can't be requested locally: failures of the temperature
sensors, missing pot, too high or too low voltage, meal is ready. The end of cooking is recognizable by the mode.

## To do

1. Replace the examples of this document by the ones of a real device.
2. Find out where the temperature is reported while the cooker keeps warm and afterwards.
3. Optional: switch for the lid warning, sensor for the start time.
4. Optional: find out the meaning of `get_cook_data` and the remaining bytes of `custom` and `setting`.
