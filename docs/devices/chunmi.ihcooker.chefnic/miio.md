# chunmi.ihcooker.chefnic – miIO commands and their support

The induction cooker is expected to report the same values as the `chunmi.ihcooker.v1`. They are described at
[chunmi.ihcooker.v1](../chunmi.ihcooker.v1/miio.md). The code of the model is located at
`devices/chunmi/ihcooker/chefnic.py`.

**Nothing was verified at a real `chunmi.ihcooker.chefnic` yet.** Please open an
[issue](https://github.com/syssi/xiaomi_cooker/issues) and add the responses of a real device.

**Heating can't be started by Home Assistant. This is intended:** an unattended induction cooker is dangerous.

| Function | Command | Support | Remark |
|---|---|---|---|
| Show the mode, temperature, target temperature, power level, step, remaining time, duration and failure | `get_prop ["all"]` | ✔ | |
| Show the recipe | `get_prop ["all"]` | ✔ | Same as the `v1`: position (1 byte), name (12 bytes) and recipe id (4 bytes). The name is encoded as GBK |
| Stop heating | `set_func ["end030307"]` | ✔ | The last two digits identify the model |
| Start, pause and continue heating | | ⊘ | Omitted intentionally |
| Manage the stored recipes, factory reset | | ⊘ | Omitted intentionally |

`ok` is expected even if nothing was stopped. Please check the device itself.

## To do

1. **Test at a real device**: state and stop while heating, with a timer, paused and after a failure.
2. Add example responses of the device to this document.
