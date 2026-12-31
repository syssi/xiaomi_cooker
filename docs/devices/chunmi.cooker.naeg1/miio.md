# chunmi.cooker.naeg1 – miIO commands and their support

The cooker is expected to provide the same commands, properties and error numbers as the `chunmi.cooker.normal5`. They
are described at [chunmi.cooker.normal5](../chunmi.cooker.normal5/miio.md) including their support by this integration.
The code of the model is located at `devices/chunmi/cooker/naeg1.py`, the protocol is implemented at
`devices/chunmi/cooker/classic.py`.

**Nothing was verified at a real `chunmi.cooker.naeg1` yet.** Please open an
[issue](https://github.com/syssi/xiaomi_cooker/issues) and add the responses of a real device.

## Programs

The default duration is shown in brackets. The profiles have got 121 bytes.

| Program | Recipe id | Duration | Start delay | Auto keep warm | Taste | Profile of the `normal5` |
|---|---|---|---|---|---|---|
| Fine rice | 1 (`0001`) | 60 min | yes | yes | yes | same |
| Quick rice | 2 (`0002`) | 40 min | yes | yes | no | same |
| Congee | 3 (`0003`) | 40-240 min (90) | yes | yes | no | same |
| Keep warm | 4 (`0004`) | 1-1440 min (1440) | no | no | no | same |
| Cake | 256 (`0100`) | 40-60 min (60) | no | no | no | differs |
| Yogurt | 257 (`0101`) | 360-720 min (480) | no | no | no | differs |
| Warm up rice | 258 (`0102`) | 30 min | no | yes | no | differs |
| Steaming | 259 (`0103`) | 10-60 min (30) | no | yes | no | differs |
| Tasty rice | 260 (`0104`) | 70 min | yes | yes | no | same |

Stewed soup and brown rice aren't provided. It isn't known whether the profiles of the other models are suitable.

Other profiles can be started by the service `xiaomi_miio_cooker.start`.

## To do

1. **Test at a real device**: state, start, stop and start delay.
2. Add example responses of the device to this document.
