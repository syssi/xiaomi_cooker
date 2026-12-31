# chunmi.ihcooker.korea1 – miIO commands and their support

The induction cooker is expected to report the same values as the `chunmi.ihcooker.exp1`. They are described at
[chunmi.ihcooker.exp1](../chunmi.ihcooker.exp1/miio.md). The code of the model is located at
`devices/chunmi/ihcooker/korea1.py`.

**Nothing was verified at a real `chunmi.ihcooker.korea1` yet.** Please open an
[issue](https://github.com/syssi/xiaomi_cooker/issues) and add the responses of a real device.

**Heating can't be started by Home Assistant. This is intended:** an unattended induction cooker is dangerous.

| Function | Command | Support | Remark |
|---|---|---|---|
| Show the mode, temperature, target temperature, power level, step, remaining time, duration and failure | `get_prop ["all"]` | ✔ | |
| Show the recipe | `get_prop ["all"]` | ✔ | Same as the `exp1`: position (1 byte), name (28 bytes) and recipe id (4 bytes). The name is encoded as CP949 |
| Stop heating | `set_func ["end030305"]` | ✔ | The last two digits identify the model |
| Start, pause and continue heating | | ⊘ | Omitted intentionally |
| Manage the stored recipes, factory reset | | ⊘ | Omitted intentionally |

`ok` is expected even if nothing was stopped. Please check the device itself.

## To do

1. **Test at a real device**: state and stop while heating, with a timer, paused and after a failure.
2. Add example responses of the device to this document.
