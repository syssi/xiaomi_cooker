# chunmi.cooker.r401 – MIoT properties and actions and their support

The protocol is the same as the one of the [chunmi.cooker.r2](../chunmi.cooker.r2/miot.md). **All properties, actions
and the profile are described there.** This document lists the differences. The code of the model is located at
`devices/chunmi/cooker/r401.py`, the common part at `devices/chunmi/cooker/miot_custom.py`.

**The integration wasn't tested at a real `chunmi.cooker.r401` yet.** The state of an idle cooker shown below was
recorded at a device, the other commands and responses are the expected ones. Please add the responses of a real device to
[#63](https://github.com/syssi/xiaomi_cooker/issues/63).

The numbers are part of the [public specification](https://home.miot-spec.com/spec/chunmi.cooker.r401).

## Differences

- The first two bytes of the profiles are `0102` instead of `0201`. The heating curves differ.
- The vendor provides two profiles for fine rice. The integration uses the one which starts with `0102` like all other
  programs of the model.

## Example of the state

Recorded at an idle cooker:

| Property | Value |
|---|---|
| `menu` | `"0404000000000000000000000000000000000005"`, the quotation marks are part of the value |
| `t-cook` | `60` |
| `t-left` | `3600` |
| `t-pre` | `0` |
| `taste` | `0` |
| `akw` | `1` |
| `temp` | `75` |
| `show-led` | `0` |
| `e-code` | `0` |

## Programs

The default duration in brackets:

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste |
|---|---|---|---|---|---|
| Fine rice | 1 | 60 min | yes | yes | yes |
| Quick rice | 2 | 40 min | yes | yes | no |
| Congee | 3 | 40-240 min (90) | yes | yes | no |
| Keep warm | 4 | 1-1440 min (1440) | no | no | no |
| Stew | 5 | 30-240 min (60) | yes | yes | no |
| Yogurt | 6 | 360-720 min (480) | no | no | no |
| Baby congee | 7 | 150-240 min (180) | yes | yes | no |
| Cake | 9 | 50-60 min (60) | no | no | no |
| Stewed soup | 10 | 90-240 min (120) | yes | yes | no |
| Reheat | 11 | 25-35 min (30) | no | yes | no |
| Oden | 12 | 90 min | yes | yes | no |
| Warm up rice | 13 | 25-35 min (30) | no | yes | no |
| Tasty rice | 14 | 70 min | yes | yes | no |
| Extra quick rice | 15 | 30 min | yes | yes | no |
| Nasi lemak | 16 | 60 min | yes | yes | no |
| Chicken rice | 17 | 60 min | yes | yes | no |
| Nasi kerabu | 18 | 60 min | yes | yes | no |

**Don't use the profiles of other models**, even if they have got the same length.

## To do

1. **Test at a real device** ([#63](https://github.com/syssi/xiaomi_cooker/issues/63)): state, start, stop, start
   delay and the display setting.
2. Add further example responses of the device to this document.
