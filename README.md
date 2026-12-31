# Xiaomi Mi Electric Rice Cooker

[![Hassfest](https://github.com/syssi/xiaomi_cooker/actions/workflows/hassfest.yaml/badge.svg?branch=develop)](https://github.com/syssi/xiaomi_cooker/actions/workflows/hassfest.yaml)
[![HACS](https://github.com/syssi/xiaomi_cooker/actions/workflows/hacs.yaml/badge.svg?branch=develop)](https://github.com/syssi/xiaomi_cooker/actions/workflows/hacs.yaml)
![GitHub stars](https://img.shields.io/github/stars/syssi/xiaomi_cooker)
![GitHub forks](https://img.shields.io/github/forks/syssi/xiaomi_cooker)
![GitHub watchers](https://img.shields.io/github/watchers/syssi/xiaomi_cooker)
[!["Buy Me A Coffee"](https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow.svg)](https://www.buymeacoffee.com/syssi)

This is a custom component for Home Assistant to integrate the Xiaomi Mi rice cookers.

Credits: Thanks to [Rytilahti](https://github.com/rytilahti/python-miio) for all the work.

## Supported devices

| Name                      | Model                  | Model no. |
| ------------------------- | ---------------------- | --------- |
|                           | chunmi.cooker.normal1  | IHFB01CM  |
| Mi IH Rice Cooker         | chunmi.cooker.normal2  | IHFB01CM, 2016DP1293  |
|                           | chunmi.cooker.normal3  | |
|                           | chunmi.cooker.normal4  | |
|                           | chunmi.cooker.normal5  | |
|                           | chunmi.cooker.najpn1   | Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.najpn1/miio.md) |
|                           | chunmi.cooker.naeg1    | Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.naeg1/miio.md) |
|                           | chunmi.cooker.normalcd1 | Experimental, not tested yet |
| Mi Smart Pressure Cooker  | chunmi.cooker.press1   | YLIH01CM  |
|                           | chunmi.cooker.press2   | |
| Mi IH Rice Cooker 4L      | chunmi.cooker.normalcd2 | Experimental, not tested yet |
| Mi IH Rice Cooker 1S      | chunmi.cooker.k1pro1   | YLIH02CM. Experimental, not tested yet |
| Mi Smart Multi Cooker     | chunmi.cooker.eh1      | |
|                           | chunmi.cooker.eh402    | Experimental, not tested yet |
| 米家智能小饭煲2           | chunmi.cooker.eh3      | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.eh3/miot.md) |
| Mijia Smart Rice Cooker Mini 2 | chunmi.cooker.c301 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.c301/miot.md) |
| Mijia Smart Rice Cooker 3L | chunmi.cooker.wy3      | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.wy3/miot.md) |
| Mijia Smart Rice Cooker 4L | chunmi.cooker.wy4      | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.wy4/miot.md) |
| Xiaomi Smart IH Rice Cooker 3L | chunmi.cooker.cmwy3 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.cmwy3/miot.md) |
|                                | chunmi.cooker.cmwy4 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.cmwy4/miot.md) |
| joyami Smart Rice Cooker S1 | chunmi.cooker.r2 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.r2/miot.md) |
| joyami Smart Rice Cooker | chunmi.cooker.r401 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.r401/miot.md) |
| 知吾煮1.6L电饭煲 | chunmi.cooker.zwz02 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.cooker.zwz02/miot.md) |
| Xiaomi Smart Multifunctional Rice Cooker | xiaomi.cooker.cmk7 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/xiaomi.cooker.cmk7/miot.md) |
| 米家智能小饭煲2           | xiaomi.cooker.cmc301 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/xiaomi.cooker.cmc301/miot.md) |
| Mijia Smart Electric Pressure Cooker 5L | chunmi.pre_cooker.eh1 | YLG01CM. Experimental, not tested yet |
| Mijia Smart Electric Pressure Cooker 2.5L | chunmi.pre_cooker.mini1 | MIoT protocol. Experimental, not tested yet. [Supported commands](docs/devices/chunmi.pre_cooker.mini1/miot.md) |
| Mi Induction Cooker       | chunmi.ihcooker.exp1   | DCL01CM. Experimental, not tested yet. State and stop only |
|                           | chunmi.ihcooker.v1     | Experimental, not tested yet |
| Xiaomi Mijia Induction Cooker 2 | chunmi.ihcooker.v2 | MCL02M. MIoT protocol. Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.v2/miot.md) |
|                           | chunmi.ihcooker.hk1 | Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.hk1/miio.md) |
|                           | chunmi.ihcooker.tw1 | Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.tw1/miio.md) |
|                           | chunmi.ihcooker.eg1 | Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.eg1/miio.md) |
|                           | chunmi.ihcooker.korea1 | Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.korea1/miio.md) |
|                           | chunmi.ihcooker.chefnic | Experimental, not tested yet. State and stop only. [Supported commands](docs/devices/chunmi.ihcooker.chefnic/miio.md) |
| Cooking robot             | imibar.cooker.mbihr3   | Experimental, not tested yet |

The `chunmi.ihcooker.exp1`, `chunmi.ihcooker.hk1`, `chunmi.ihcooker.tw1`, `chunmi.ihcooker.eg1`, `chunmi.ihcooker.korea1`, `chunmi.ihcooker.chefnic` and `chunmi.ihcooker.v2` are induction cookers. For safety reasons, they can be monitored and stopped but not started by this integration. The entities to start and adjust a program are not available.

The `chunmi.ihcooker.v1` is an induction cooker which can be started. **Heating starts immediately without a confirmation at the device. Never leave it unattended and don't start it by an automation while nobody is at home.** Please make sure there is a suitable pot with content on the cooker. The programs simmer (90 °C) and keep warm (60 °C) hold a temperature for up to 4 hours. Low, medium and high heat use a fixed power level (20, 50 and 80 of 99) for up to 60 minutes. The numbers **power level** (1-99) and **target temperature** (40-190 °C) change the value of the selected program. They are applied at the next start and don't affect a running program. The buttons **pause** and **resume** are available only while the cooker is heating or paused. Resuming continues heating immediately. A start delay isn't supported.

The `imibar.cooker.mbihr3` can't be started by Home Assistant. The state and the stop button are provided only.

This integration supports devices which use the legacy miIO protocol or the newer MIoT protocol. If your MIoT model isn't listed, please try [Xiaomi Miot Auto](https://github.com/al-one/hass-xiaomi-miot).

The commands of each model and their support by this integration are documented at [docs/devices](docs/devices).

<!-- ha-marketplace:exclude-start -->
## Install

[![Open your Home Assistant instance and open the repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=syssi&repository=xiaomi_cooker&category=integration)

1. Use the button or search for `Xiaomi Mi Electric Rice Cooker` in the Marketplace of Home Assistant.
2. Download the integration and restart Home Assistant.

The Marketplace replaces HACS since Home Assistant 2026.11. Alternatively, copy the folder `custom_components/xiaomi_miio_cooker` to the folder `custom_components` of your Home Assistant configuration and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Setup

1. Retrieve the access token of your cooker by following the instructions on [Retrieving the Access Token](https://www.home-assistant.io/integrations/xiaomi_miio/#retrieving-the-access-token).
2. Go to *Settings* > *Devices & services* > *Add integration* and search for `Xiaomi Mi Electric Rice Cooker`.
3. Enter the IP address and the access token. The model is detected automatically. The cooker must be reachable during the setup.

New cookers may be suggested at *Settings* > *Devices & services* as soon as they connect to your network. The access token is still required.

Repeat the steps to add another cooker. The update interval (30 seconds by default) can be changed at the options of the integration.

### Migration from YAML

An existing `xiaomi_miio_cooker` configuration is imported automatically. The ids of the sensors don't change. Remove the configuration from your `configuration.yaml` afterwards and restart Home Assistant. All options including `scan_interval` are retained.

### Removal

1. Go to *Settings* > *Devices & services* > *Xiaomi Mi Electric Rice Cooker*, open the menu of the cooker and select *Delete*. Your own recipes are deleted, too: Copy the profiles first if you want to keep them.
2. Remove the `xiaomi_miio_cooker` configuration from your `configuration.yaml` if there is still one. Otherwise the cooker is imported again.
3. Remove the integration in the Marketplace or delete the folder `custom_components/xiaomi_miio_cooker`. Restart Home Assistant.

The favorite and the device settings are stored at the cooker and aren't changed.

## Cooking

1. Select a **program**. The other settings are reset to the defaults of the program.
2. Adjust the **cooking duration**, **start delay**, **auto keep warm** and **taste** if required. A setting is unavailable if it isn't supported by the program.
3. Turn on the switch **cooking**. The settings are sent to the cooker and it starts heating. Changing them afterwards doesn't affect the running cooking process.

Turning the switch **cooking** on starts the selected program unless the cooker is busy already. It's on until the cooker is idle again, that is also during the start delay and while keeping warm. Turning it off stops the cooker.

The buttons **start** and **stop** are an alternative to the switch and disabled by default. Enable them at the settings of the entity if you need them. The stop button is enabled by default at the `chunmi.pre_cooker.eh1` and `chunmi.pre_cooker.mini1` because the switch can't replace it there. The same applies to the models which can't be started by this integration: the `imibar.cooker.mbihr3` and all induction cookers except the `chunmi.ihcooker.v1`.

The **taste** is the hardness of the rice: soft, moderate (default) or rigid. It's supported by the program fine rice only. At the `chunmi.cooker.normal1` to `chunmi.cooker.normal5`, the `chunmi.cooker.najpn1` and the `chunmi.cooker.naeg1` it changes the heating curve: soft rice absorbs water for 18 minutes, moderate rice for 15 minutes and rigid rice for 12 minutes.

The start delay is used once and reset afterwards. All models except the `chunmi.cooker.eh1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.eh402`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7` are programmed with a time of day: the clock of the cooker must match the time zone of Home Assistant. The meal must be ready within the next 24 hours.

The button **synchronize clock** sets the clock of the `chunmi.cooker.normal2` and `chunmi.cooker.normal3` to the time of Home Assistant. It's available only while the cooker is idle. Press it if the display shows the wrong time and after the change to or from daylight saving time.

The button **silence reminder** silences the repeated reminder tone of the `chunmi.cooker.normal2`. It doesn't stop cooking or keeping warm.

The **favorite** is a program which is stored at the cooker and can be started without Home Assistant. At the `chunmi.cooker.normal2` it's the last entry of the menu (自选): Select it by the right button and press start. Selecting another favorite replaces the stored recipe but doesn't start cooking. Starting a program doesn't change the favorite. It can be changed only while the cooker is idle. Your own favorite recipe is shown as `Recipe 291` for example. It can't be restored by the integration.

### Own recipes

You can add your own recipes to the program selection. They are stored by Home Assistant, belong to a single cooker and are retained by updates of the integration.

1. Open *Settings > Devices & services > Xiaomi Miio Cooker* and select *Add recipe* at the menu of the cooker.
2. Enter a **name** and the **profile**. The profile consists of hexadecimal digits and must be made for the model of the cooker.

The recipe is available immediately. It can be changed or deleted at the same page. The integration is reloaded for a moment, a running cooking process isn't affected.

* The length, the duration and the checksum of the profile are checked. The checksum doesn't match anymore if you change the profile: Submit the form, enable *Correct the checksum* and submit it again.
* **The effect of the profile on the food and the cooker isn't checked.** Stay close to the cooker if you use it for the first time.
* The cooker reports the number of a recipe only. For this reason a recipe is shown by the name of the provided program unless it has got its own number. It can be used as **favorite** only if it has got its own number of 256 or higher. The number is stored at the first two bytes of the profile of the `chunmi.cooker.normal1` to `normal5`, `najpn1`, `naeg1`, `press1` and `press2`: Replace `0100` (cake) by `0123` for example.
* The `chunmi.cooker.eh1` doesn't show the names of own recipes while cooking.
* Own recipes aren't available for the `chunmi.pre_cooker.eh1`, `chunmi.ihcooker.exp1`, `chunmi.ihcooker.v2`, `chunmi.ihcooker.hk1`, `chunmi.ihcooker.tw1`, `chunmi.ihcooker.eg1`, `chunmi.ihcooker.korea1`, `chunmi.ihcooker.chefnic` and `imibar.cooker.mbihr3`.

### Pressure cooker `chunmi.pre_cooker.eh1`

The support is experimental and wasn't tested yet. Please stay close to the cooker.

* Cooking can be started only if the lid is closed and locked, the cooker is idle and the pressure is released completely.
* The **cooking duration** is the time the pressure is held. Heating up and releasing the pressure takes additional time.
* The start can't be delayed by the integration and the taste can't be changed. The service `start` accepts the provided programs only.
* Stopping switches the heating off. The pot is still under pressure afterwards: the **mode** is `pressurized` until the pressure is released. Don't open the lid before.
* The modes `finished` and `lid_unlocked` must be confirmed at the cooker or by the stop button before cooking can be started again.

### Pressure cooker `chunmi.pre_cooker.mini1`

The support is experimental and wasn't tested yet. Please stay close to the cooker.

* Cooking can be started only if the cooker is idle and reports a locked lid. **It doesn't report the pressure and might report a locked lid if there is no lid at all.** Please check both before you start or open it.
* The **cooking duration** is the time the pressure is held. Heating up and releasing the pressure takes additional time.
* The start can be delayed if the program supports it. The taste can't be changed.
* **Own recipes are cooked under pressure without any check of their content.** Use profiles which are made for this model only and stay close to the cooker.
* The programs for low temperature cooking and for cooking with an open lid aren't provided.
* Stopping switches the heating off. The pot can still be under pressure afterwards. Don't open the lid before the pressure is released.
* The mode `finished` is confirmed by the stop button or by starting the next program. The mode `lid_unlocked` must be confirmed by the stop button before cooking can be started again.

## Entities

| Type   | Entities |
|--------|----------|
| Select | program, taste, favorite (taste is not available for `chunmi.cooker.eh1`, `chunmi.cooker.eh402`, `chunmi.pre_cooker.eh1` and `chunmi.pre_cooker.mini1`, favorite is not available for `chunmi.cooker.eh1`, `chunmi.cooker.eh402`, `chunmi.cooker.normalcd1`, `chunmi.cooker.normalcd2`, `chunmi.cooker.k1pro1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.eh1`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7`) |
| Number | cooking duration, start delay (not available for `chunmi.ihcooker.v1`) |
| Number (`chunmi.ihcooker.v1` only) | power level, target temperature |
| Switch | cooking, auto keep warm (not available for `chunmi.ihcooker.v1`) |
| Switch (`chunmi.ihcooker.v1` only) | Wi-Fi light |
| Number (device settings) | display timeout, lid open timeout, lid warning time (not available for `chunmi.cooker.eh1`, `chunmi.cooker.eh402`, `chunmi.cooker.normalcd1`, `chunmi.cooker.normalcd2`, `chunmi.cooker.k1pro1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.eh1`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7`) |
| Switch (device settings) | display always on (not available for `chunmi.pre_cooker.mini1` and `xiaomi.cooker.cmk7`) |
| Switch (device settings) | delayed lid warning (not available for `chunmi.cooker.eh1`, `chunmi.cooker.eh402`, `chunmi.cooker.normalcd1`, `chunmi.cooker.normalcd2`, `chunmi.cooker.k1pro1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.eh1`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7`) |
| Button | start, stop (disabled by default, see [cooking](#cooking)) |
| Button (`chunmi.cooker.normal2` only) | silence reminder |
| Button (`chunmi.ihcooker.v1` only) | pause, resume |
| Button (device settings) | synchronize clock (`chunmi.cooker.normal2` and `chunmi.cooker.normal3` only) |
| Sensor | mode, program, temperature, remaining, duration, favorite (not available for `chunmi.cooker.k1pro1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.eh1`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7`) |
| Sensor (`chunmi.ihcooker.v1`, `chunmi.ihcooker.v2`, `chunmi.ihcooker.hk1`, `chunmi.ihcooker.tw1`, `chunmi.ihcooker.eg1`, `chunmi.ihcooker.korea1`, `chunmi.ihcooker.chefnic` and `chunmi.ihcooker.exp1` only) | recipe name, power level, target temperature |
| Sensor (`chunmi.ihcooker.v1` only) | voltage, electronics temperature |
| Sensor | error (not available for `chunmi.cooker.press1` and `chunmi.cooker.press2`) |
| Sensor (`chunmi.pre_cooker.eh1` only) | pressure |
| Sensor (`imibar.cooker.mbihr3` only) | remaining rice, reminder |
| Binary sensor | lid (`chunmi.pre_cooker.eh1` and `chunmi.cooker.k1pro1` only), lid lock (`chunmi.pre_cooker.eh1` and `chunmi.pre_cooker.mini1` only) |
| Sensor (available while cooking) | program phase, program phase id, program phase description, rice_id, taste, taste_phase |

The sensors **program** and **favorite** provide the name of the selected program and of the favorite, `cake` for example. Your own recipes are shown by their name. Unknown programs are shown by their number, `Recipe 291` for example.

The sensors **mode**, **program phase** and **program phase description** provide a key, `running` or `preheating` for example. Dashboards show the translated text. Use the key in automations and `state_translated()` in templates if you need the text. The state is unknown if the name of the phase isn't known. Unknown modes are shown as reported by some models.

The sensors program phase id, rice_id, taste_phase, voltage and electronics temperature are disabled by default. Enable them at the settings of the entity if you need them. They are still enabled if the cooker was imported from YAML.

The sensor **remaining** provides the minutes until the meal is ready. It's `0` if the cooker is idle or keeps the food warm automatically. Some models don't report it while they wait for a delayed start: It's unknown until cooking starts.

The `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.wy3` and `chunmi.cooker.wy4` report the program phase only while they cook fine rice or quick rice, the `chunmi.cooker.c301` and `chunmi.cooker.eh3` only while they cook fine rice or extra quick rice. The **temperature** of these models is the one of the lid. The `xiaomi.cooker.cmc301` reports the temperature while it cooks or waits for a delayed start, the program phase only while it cooks fine rice or extra quick rice. The `xiaomi.cooker.cmk7` reports both only while it cooks fine rice. The `chunmi.cooker.r2`, `chunmi.cooker.r401` and `chunmi.cooker.zwz02` always report the temperature, the program phase only while they cook fine rice or quick rice.

The sensor **error** provides the reason of a failure, `no_pot` for example. Unknown numbers are shown as `Error 12` for example. It's `none` if there is no failure.

The stop button, the switch and the service `stop` select the command which is supported by the model and the firmware version of the cooker.

The device settings are stored at the cooker and independent of the selected program:

* **Display always on**: The display isn't switched off. The `chunmi.cooker.eh1`, `chunmi.cooker.eh402` and `chunmi.pre_cooker.eh1` must be idle to change it.
* **Display timeout**: Minutes until the display is switched off.
* **Lid open timeout**: Minutes until the cooker stops because of an open lid. The `chunmi.cooker.normal2` applies it while keeping warm only.
* **Lid warning time**: Seconds the cooker warns before it stops because of the open lid.
* **Delayed lid warning**: Delay the warning of an open lid.

Dashboard example:

```yaml
type: entities
title: Rice cooker
entities:
  - switch.xiaomi_miio_cooker_cooking
  - select.xiaomi_miio_cooker_program
  - number.xiaomi_miio_cooker_cooking_duration
  - number.xiaomi_miio_cooker_start_delay
  - switch.xiaomi_miio_cooker_auto_keep_warm
  - select.xiaomi_miio_cooker_taste
  - sensor.xiaomi_miio_cooker_mode
  - sensor.xiaomi_miio_cooker_remaining
  - sensor.xiaomi_miio_cooker_temperature
```

## Use cases

* Fill the cooker in the morning and let the rice be ready for dinner.
* Get a notification when the rice is ready or if the cooker reports a failure.
* Use your own recipes which aren't provided by the cooker.

### Notify when the rice is ready

```yaml
alias: Rice is ready
triggers:
  - trigger: state
    entity_id: sensor.xiaomi_miio_cooker_mode
    from: running
    to:
      - auto_keep_warm
      - waiting
actions:
  - action: notify.notify
    data:
      message: The rice cooker has finished.
```

The mode changes to `waiting`, too, if cooking is stopped by hand. The pressure cookers `chunmi.pre_cooker.eh1` and `chunmi.pre_cooker.mini1` report `finished` instead.

### Cook with a delay

This script starts the program five hours later. Fill the pot and close the lid before you run it: The cooker doesn't know if there is food and water in the pot.

```yaml
alias: Rice in five hours
sequence:
  - action: select.select_option
    target:
      entity_id: select.xiaomi_miio_cooker_program
    data:
      option: fine_rice
  - action: number.set_value
    target:
      entity_id: number.xiaomi_miio_cooker_start_delay
    data:
      value: 300
  - action: switch.turn_on
    target:
      entity_id: switch.xiaomi_miio_cooker_cooking
```

The order is important because the start delay is reset if another program is selected.

## Data updates

The integration polls the cooker locally every 30 seconds. The cloud isn't used. The interval can be changed at the options of the integration. The state is updated immediately after a command was sent by Home Assistant. Changes made at the cooker are visible after the next update.

## Known limitations

* Only the [supported devices](#supported-devices) can be used.
* A running program can't be changed. Stop the cooker and start it again.
* The cooker provides the id of the favorite only, not its profile. A favorite which was replaced can't be restored unless it's one of the programs or own recipes.
* The start delay depends on the clock of the cooker at most of the models.

## Troubleshooting

### The cooker can't be added

Make sure the cooker is connected to your Wi-Fi network and can be reached by Home Assistant. Home Assistant and the cooker should be part of the same subnet because some devices ignore requests of other networks. Check the token: It consists of 32 hexadecimal characters.

### The entities are unavailable

* The cooker is unplugged or isn't connected to your Wi-Fi network.
* The IP address has changed: Home Assistant applies the new one automatically if it notices the DHCP request of the cooker. This isn't possible if they are part of different networks. Use *Reconfigure* at the menu of the integration in this case or assign a fixed IP address at your router.
* The token has changed because the cooker was reset or set up again by the app: Home Assistant asks for the new token if the cooker rejects the old one. Some models may not respond at all. Use *Reconfigure* in this case.

### Cooking starts at the wrong time

Compare the clock of the cooker with the time of Home Assistant. Press the button **synchronize clock** if your model provides it.

## Services

The services are required to cook your own profiles only.

### `xiaomi_miio_cooker.start`

```yaml
action: xiaomi_miio_cooker.start
data:
  profile: "010088010001000028000012000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c00089178320600001e8278666e041000826e00690fff96666e0469100082826e0069100069005a00000000000000b267"
  duration: 50
```

| Attribute        | Optional | Description                                                                |
|------------------|----------|----------------------------------------------------------------------------|
| `profile`        |       no | Profile data which describes the temperature curve.                        |
| `device_id`      |      yes | Cooker(s) to start. Required if there is more than one cooker.             |
| `duration`       |      yes | Cooking duration in minutes. The duration of the rice programs is fixed.   |
| `schedule`       |      yes | Delay in minutes until cooking starts.                                     |
| `auto_keep_warm` |      yes | Keep the food warm after cooking.                                          |

An option is rejected if it isn't supported by the profile. Profiles are model specific: a cooker may refuse to start if the profile was made for another model. Some examples can be found in the [cooker_profiles.json](https://github.com/rytilahti/python-miio/blob/master/miio/data/cooker_profiles.json) of python-miio:

- `MODEL_PRESSURE`: `chunmi.cooker.press1`, `chunmi.cooker.press2`
- `MODEL_NORMAL1`: `chunmi.cooker.normal1`
- `MODEL_NORMAL_GROUP1`: `chunmi.cooker.normal2`, `chunmi.cooker.normal5`
- `MODEL_NORMAL_GROUP2`: `chunmi.cooker.normal3`, `chunmi.cooker.normal4`

### `xiaomi_miio_cooker.stop`

| Attribute   | Optional | Description                                            |
|-------------|----------|--------------------------------------------------------|
| `device_id` |      yes | Cooker(s) to stop. All cookers are stopped if omitted. |

### `xiaomi_miio_cooker.set_favorite`

Stores your own profile as favorite of the cooker. Cooking isn't started. The previous favorite is replaced and can't be read from the cooker. The cooker selects the recipe, too.

```yaml
action: xiaomi_miio_cooker.set_favorite
data:
  profile: "010088010001000028000012000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c00089178320600001e8278666e041000826e00690fff96666e0469100082826e0069100069005a00000000000000b267"
```

| Attribute   | Optional | Description                                                                 |
|-------------|----------|-----------------------------------------------------------------------------|
| `profile`   |       no | Profile data. The first two bytes are the id of the recipe: `0100` or higher. |
| `device_id` |      yes | Cooker(s) to change. Required if there is more than one cooker.             |

The cooker must be idle. The service isn't available for the `chunmi.cooker.eh1`, `chunmi.cooker.eh402`, `chunmi.cooker.normalcd1`, `chunmi.cooker.normalcd2`, `chunmi.cooker.k1pro1`, `chunmi.cooker.c301`, `chunmi.cooker.cmwy3`, `chunmi.cooker.cmwy4`, `chunmi.cooker.eh3`, `chunmi.cooker.r2`, `chunmi.cooker.r401`, `chunmi.cooker.wy3`, `chunmi.cooker.wy4`, `chunmi.cooker.zwz02`, `chunmi.pre_cooker.eh1`, `chunmi.pre_cooker.mini1`, `xiaomi.cooker.cmc301` and `xiaomi.cooker.cmk7`.

## Debugging

If the custom component doesn't work out of the box for your device please update your configuration to increase the log level:

```
logger:
  default: warn
  logs:
    custom_components.xiaomi_miio_cooker: debug
    miio: debug
```

The values reported by the cooker can be downloaded at the menu of the integration by *Download diagnostics*. Please attach the file if you create an issue. The token, the IP address and the MAC address are removed.
