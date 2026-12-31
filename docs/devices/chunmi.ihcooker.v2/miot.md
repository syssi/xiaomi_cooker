# chunmi.ihcooker.v2 – MIoT properties and actions and their support

This document lists the known properties and actions of the induction cooker (MCL02M) and shows how far they are
supported by this integration. The code of the model is located at `devices/chunmi/ihcooker/v2.py`. The numbers are part
of the [public specification](https://home.miot-spec.com/spec/chunmi.ihcooker.v2).

**The integration wasn't tested at a real `chunmi.ihcooker.v2` yet.** The action `pause` (2.3) without parameters was
confirmed by a user at [python-miio#1976](https://github.com/rytilahti/python-miio/issues/1976) (firmware `2.2.0_0016`).
Stopping by `cancel-cooking` (2.2) has got the same format and is expected to work, too. Please open an
[issue](https://github.com/syssi/xiaomi_cooker/issues) and add the responses of a real device.

**Heating can't be started by Home Assistant. This is intended:** an unattended induction cooker is dangerous.

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Properties

A property is unknown if its `code` isn't `0`. The state is required.

| Property | Name | Meaning | Support |
|---|---|---|---|
| 3.3 | `work-status` | Operation mode, see below | ✔ sensor mode |
| 3.27 | `finish` | `1`: finished | ✔ sensor mode if the cooker is idle |
| 3.1 | `menu` | Position (1 byte), recipe id (4 bytes), name (GBK) and an unknown byte, hex | ✔ sensors program and recipe name |
| 3.2 | `phase` | Current step of the recipe | ◐ sensor program phase id, number only |
| 3.4 | `cook-time` | Duration in minutes | ✔ sensor duration |
| 2.5 | `left-time` | Remaining minutes. Recipes with multiple steps may report the ones of the current step | ✔ sensor remaining |
| 3.7 | `temperature` | Current temperature in °C | ✔ sensor temperature |
| 3.8 | `target-temperature` | Target temperature in °C, `0` is handled as none | ✔ sensor target temperature |
| 3.9 | `fire-gears` | Power level (0-99) | ✔ sensor power level |
| 3.13 | `error-code` | Error number, see below | ✔ sensor error |
| 2.1 | `status` | Same as 3.3 | ⊘ |
| 2.3, 2.7 | `on`, `heat-level` | Can be written. The effect is unknown | ⊘ |
| 3.5 | `appoint-time` | Delayed start in minutes. It isn't known whether it's the remaining time | ✘ |
| 3.6 | `pause-time` | Seconds of the pause | ✘ |
| 3.10, 3.39 | `step-time`, `step-total-time` | Times of the steps | ✘ |
| 3.24, 3.33, 3.35, 3.38 | `buzzer-mark`, `finish-push`, `time-out`, `wifiled-status` | Settings | ✘ |
| 3.40 | `reset-status` | Reset of the cooker | ⊘ **dangerous, never write it** |

| `work-status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Heating | ✔ `running` |
| `4` | Waiting for the delayed start | ✔ `pre_cook`, the remaining time is unknown |
| `8` | Failure | ✔ `error` and sensor error |
| `9` | A timer is running without heating | ✔ `timing` |
| `10` | Heating with a timer | ✔ `running` |
| `11` | Switched off | ✔ `shutdown`, handled as idle |
| `12` | Paused | ✔ `pause` |
| `14` | Ingredients should be added | ✔ `add_ingredients` |
| `18`, `19` | Stopped, finished | ✔ `finished`, handled as idle |
| `20` | The firmware is updated | ✔ `updating`, handled as idle |

| `error-code` | Meaning |
|---|---|
| `2` | No pot |
| `3`, `4` | Voltage too high or too low |
| `5` | Pot too hot (bottom sensor) |
| `7` | Electronics too hot |
| `8` | Temperature sensor of the electronics defective |
| `10` | Bottom sensor defective |
| `11` | Internal communication failed |
| `12` | Broken wire, shown as failure of the electronics |

Other numbers are shown as `Error 6` for example.

## Actions

| Action | Name | Purpose | Support |
|---|---|---|---|
| 2.2 | `cancel-cooking` | Stop heating | ✔ |
| 2.3 | `pause` | Pause | ✘ |
| 2.1, 3.1 | `start-cook`, `start-cooking` | Start heating | ⊘ dangerous |
| 3.2 to 3.4, 3.7, 3.8 | `pause-cooking`, `pause-recover`, `cancel-cooking`, `continue-cooking`, `next-step-cooking` | Control a recipe | ⊘ |
| 3.5, 3.6 | `set-menu`, `delete-menu` | Manage the stored recipes | ⊘ |
| 3.9 | `factory-reset` | Factory reset | ⊘ dangerous |
| 3.10 to 3.16 | `set-charge`, `set-wifi-state`, `set-timeout`, `set-info`, … | Settings and diagnosis | ✘ |

### `cancel-cooking` (2.2) ✔

```
→ action {"did": "call-2-2", "siid": 2, "aiid": 2, "in": []}
← {"did": "call-2-2", "siid": 2, "aiid": 2, "code": 0, "out": []}
```

An error is shown if the `code` isn't `0`. **Please check the device itself.**

## To do

1. **Test at a real device**: state and stop while heating, with a timer, paused and after a failure.
2. Add example responses of the device to this document.
3. Optional: pause and resume.
