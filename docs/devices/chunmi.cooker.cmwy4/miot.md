# chunmi.cooker.cmwy4 – MIoT properties and actions and their support

The cooker provides the same properties, actions, error numbers and recipe ids as the `chunmi.cooker.wy4`. They are
described at [chunmi.cooker.wy4](../chunmi.cooker.wy4/miot.md) including their support by this integration. The code of
the model is located at `devices/chunmi/cooker/cmwy4.py`.

The numbers are part of the [public specification](https://home.miot-spec.com/spec/chunmi.cooker.cmwy4).

**Nothing was verified at a real `chunmi.cooker.cmwy4` yet.** Please open an
[issue](https://github.com/syssi/xiaomi_cooker/issues) and add the responses of a real device.

## Differences

| Subject | `chunmi.cooker.cmwy4` | `chunmi.cooker.wy4` |
|---|---|---|
| Duration of the program stewed soup | 60-240 min (120) | 60-240 min (60) |
| First two bytes of the profiles | `0110` | `0107` |
| Parameters of `set-menu` (3.3), not used by the integration | `10`: profile, `22`: tone (`0` or `1`) | `11`: text |

The heating curves of all programs are the same.

## To do

1. **Test at a real device**: state, start, stop and start delay.
2. Add example responses of the device to this document.
