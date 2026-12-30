# chunmi.cooker.zwz02 – MIoT properties and actions and their support

The protocol is the same as the one of the [chunmi.cooker.r2](../chunmi.cooker.r2/miot.md). **All properties, actions
and the profile are described there.** This document lists the differences. The code of the model is located at
`devices/chunmi/cooker/zwz02.py`, the common part at `devices/chunmi/cooker/miot_custom.py`.

**Nothing was verified at a real `chunmi.cooker.zwz02` yet.** The commands and responses are the expected ones, the
examples weren't recorded at a device. Please add the responses of a real device to
[#73](https://github.com/syssi/xiaomi_cooker/issues/73).

The numbers are part of the [public specification](https://home.miot-spec.com/spec/chunmi.cooker.zwz02).

## Differences

- The property 4.22 (`t-pre`) reports minutes instead of seconds.
- The property 4.21 (`t-left`) is expected to start at 0 again after 65535 seconds. The integration takes it into account
  while the program keep warm is running. The remaining time is too high if Home Assistant is restarted after more than
  18 hours of keeping warm.
- There is the additional program instant noodles. Nasi lemak, chicken rice and nasi kerabu don't exist.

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
| Instant noodles | 8 | 20 min | no | no | no |
| Cake | 9 | 55-60 min (60) | no | no | no |
| Stewed soup | 10 | 90-240 min (120) | yes | yes | no |
| Reheat | 11 | 25-35 min (30) | no | yes | no |
| Oden | 12 | 90 min | yes | yes | no |
| Warm up rice | 13 | 25-35 min (30) | no | yes | no |
| Tasty rice | 14 | 70 min | yes | yes | no |
| Extra quick rice | 15 | 30 min | yes | yes | no |

**Don't use the profiles of other models**, even if they have got the same length.

## To do

1. **Test at a real device** ([#73](https://github.com/syssi/xiaomi_cooker/issues/73)): state, start, stop, start
   delay and the display setting.
2. Add example responses of the device to this document.
