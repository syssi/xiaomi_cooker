# xiaomi.cooker.cmc301 – MIoT properties and actions and their support

This document lists the known properties and actions of the cooker and shows how far they are supported by this
integration. The code of the model is located at `devices/xiaomi/cooker/cmc301.py`. It is based on the
[chunmi.cooker.eh3](../chunmi.cooker.eh3/miot.md): the format of the profiles is the same. The numbers of the properties
and actions, the recipe ids and the error numbers differ.

**The integration wasn't tested at a real `xiaomi.cooker.cmc301` yet.** The responses which are described as recorded or observed
at a real device were reported by users, the others are the expected ones.

The cooker uses the MIoT protocol: `get_properties`, `set_properties` and `action` address a property by `siid` and
`piid` and an action by `siid` and `aiid`. The numbers are part of the
[public specification](https://home.miot-spec.com/spec/xiaomi.cooker.cmc301).

Support:

- ✔ **supported:** used by the integration.
- ◐ **partly supported:** some of the values or functions aren't used or their meaning is unknown.
- ✘ **not supported:** could be useful but isn't implemented.
- ⊘ **omitted intentionally:** not useful for Home Assistant, redundant or dangerous.

## Reading

| Property | Name | Meaning | Support |
|---|---|---|---|
| 2.1 | `status` | Operation mode, see below | ✔ sensor mode |
| 2.2 | `fault` | Error number, `0` if there is none. See below | ✔ sensor error |
| 2.19 | `recipe-id` | Recipe id | ✔ sensor program |
| 2.20 | `target-time` | Cooking duration in minutes | ✔ sensor duration |
| 2.21 | `left-time` | Seconds until the meal is ready. Expected to be the remaining ones if the program is keep warm, too | ✔ sensor remaining |
| 2.26 | `texture` | `0`: soft, `1`: moderate, `2`: rigid | ✔ sensor taste |
| 2.28 | `cook-temp-history` | Temperatures of the current cooking process | ✔ sensors temperature and program phase |
| 7.1 | `remote-controllable` | The cooker may be started remotely | ✔ checked before a program is started |
| 2.29 | `pan-status` | Expected to report that the water is boiling and the noodles can be added, not a missing pot | ✘ not verified at a real cooker |
| 2.30 | `recipe-type` | `0`: official, `1`: cloud, `2`: own recipe | ✘ |
| 2.3 | `cook-mode` | Cooking type of the built-in programs | ⊘ |
| 2.31 | `set-factory-reset-flag` | Factory reset | ⊘ dangerous, never write it |
| 2.32, 6.2 | `on`, `debug` | Tone of the action 2.5 and diagnosis | ⊘ |

| `status` | Meaning | Support |
|---|---|---|
| `1` | Idle | ✔ `waiting` |
| `2` | Cooking | ✔ `running` |
| `3` | Waiting for the delayed start | ✔ `pre_cook` |
| `4` | Keeping warm | ✔ `auto_keep_warm` |
| `5` | Failure | ✔ `error` and sensor error |
| `6` | The firmware is updated | ✔ `updating`, handled as idle but can't be started |
| `7` | Cooking is finished | ✔ `finished`, handled as idle |

| `fault` | Meaning |
|---|---|
| `5`, `6` | Temperature sensor of the lid or of the pot defective |
| `7` | Internal communication failed |

A missing pot isn't reported. Other numbers are shown as `Error 8` for example.

The history consists of two bytes in front and a byte per temperature in °C. `aa` marks the beginning of the next stage.
The integration requests it while a program is running or its start is delayed. It's empty until the cooker records the
first temperature. The program phase is known for fine rice and extra quick rice only. The rice id isn't reported.

A real cooker with the firmware `1.1.3` was still waiting for the delayed start (`3`) when the remaining time of congee
fell below the cooking duration. The history grew nevertheless: `1a1a1a`, `1a1a1a1a`, `1a1a1a1a1a`. It's empty after
cooking was stopped.

## Actions

| Action | Name | Purpose | Support |
|---|---|---|---|
| 2.6 | `start-recipe-cook` | Start a cooking profile (property 27) | ✔ |
| 2.2 | `cancel-cooking` | Stop cooking, confirm the end | ✔ |
| 6.1, 6.2 | `set-setting`, `get-setting` | Display and notification settings (property 1) | ◐ |
| 2.5 | `set-recipe` | Store a recipe at the cooker | ✘ |
| 2.1 | `start-cook` | Start a built-in program | ⊘ 2.6 is used |

```
→ action {"did": "call-2-6", "siid": 2, "aiid": 6, "in": [{"piid": 27, "value": "<profile, 176 bytes hex>"}]}
← {"did": "call-2-6", "siid": 2, "aiid": 6, "code": 0, "out": []}
```

The integration requests `remote-controllable` and the `status` directly before. **Nothing is started if the remote
control is disabled at the cooker or if the cooker isn't idle.** If the previous program is finished (`7`), the end is
confirmed by `cancel-cooking` first. Stopping is always possible.

The settings consist of four bytes. If byte 0 is `01`, the display is always on. The other ones are retained.

## Profiles

The bytes are described at the [chunmi.cooker.eh3](../chunmi.cooker.eh3/miot.md). Recipes with an id above 4 are sent
with the position `5` and without the flag `80` to retain the recipe which is stored at the cooker. Profiles with the ids
1 to 4 are expected to replace the stored recipe of the button.

A delayed start is the time until the meal is ready. It doesn't depend on the clock of the cooker. Extra quick rice is
expected to take 40 instead of 28 minutes if the start is delayed. The integration takes it into account.

Supported programs (the default duration in brackets):

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 2 | 60 min | yes | yes | yes |
| Extra quick rice | 1 | 28 min | yes | yes | no |
| Congee | 3 | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 | 1-1440 min (1440) | no | no | no |
| Stew | 5 | 30-240 min (60) | yes | yes | no |
| Tasty rice | 6 | 70 min | yes | yes | no |
| Brown rice | 7 | 105 min | yes | yes | no |
| Oden | 8 | 90 min | yes | yes | no |
| Reheat | 9 | 25-35 min (30) | no | yes | no |
| Stewed soup | 10 | 90-140 min (120) | yes | yes | no |
| Cake | 11 | 55-60 min (60) | no | no | no |
| Instant noodles | 12 | 20 min | no | no | no |
| Baby congee | 13 | 150-240 min (180) | yes | yes | no |
| Yogurt | 14 | 360-720 min (480) | no | no | no |

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

## To do

1. **Test at a real device:** state, start, stop, start delay and remote control.
2. Add example responses of the device to this document.
