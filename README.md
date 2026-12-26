# Xiaomi Mi Electric Rice Cooker

[![Hassfest](https://github.com/syssi/xiaomi_cooker/actions/workflows/hassfest.yaml/badge.svg?branch=develop)](https://github.com/syssi/xiaomi_cooker/actions/workflows/hassfest.yaml)
[![HACS](https://github.com/syssi/xiaomi_cooker/actions/workflows/hacs.yaml/badge.svg?branch=develop)](https://github.com/syssi/xiaomi_cooker/actions/workflows/hacs.yaml)
![GitHub stars](https://img.shields.io/github/stars/syssi/xiaomi_cooker)
![GitHub forks](https://img.shields.io/github/forks/syssi/xiaomi_cooker)
![GitHub watchers](https://img.shields.io/github/watchers/syssi/xiaomi_cooker)
[!["Buy Me A Coffee"](https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow.svg)](https://www.buymeacoffee.com/syssi)

This is a custom component for home assistant to integrate the Xiaomi Mi Electric Rice Cooker V2.

Please follow the instructions on [Retrieving the Access Token](https://www.home-assistant.io/integrations/xiaomi_miio/#xiaomi-cloud-tokens-extractor) to get the access token of your cooker.

Credits: Thanks to [Rytilahti](https://github.com/rytilahti/python-miio) for all the work.

## Supported devices

| Name                      | Model                  | Model no. |
| ------------------------- | ---------------------- | --------- |
|                           | chunmi.cooker.normal1  | IHFB01CM  |
| Mi IH Rice Cooker         | chunmi.cooker.normal2  | IHFB01CM, 2016DP1293  |
|                           | chunmi.cooker.normal3  | |
|                           | chunmi.cooker.normal4  | |
|                           | chunmi.cooker.normal5  | |
| Mi Smart Pressure Cooker  | chunmi.cooker.press1   | YLIH01CM  |
|                           | chunmi.cooker.press2   | |
| Mi Smart Multi Cooker     | chunmi.cooker.eh1      | |

## Features

### Rice Cooker V2

* Start cooking a profile
* Stop cooking
* Sensors
  - mode
  - menu
  - temperature
  - remaining
  - duration
  - favorite
  - state (available while cooking)
  - rice_id (available while cooking)
  - taste (available while cooking)
  - taste_phase (available while cooking)
  - stage_name (available while cooking)
  - stage_description (available while cooking)
* Controls
  - Program
  - Cooking duration
  - Start delay
  - Auto keep warm
  - Start and stop buttons
* Switches
  - TODO: Buzzer on/off
  - TODO: Turn off the backlight on idle
* Chart
  - TODO: Temperature History (Like the temperature chart of the weather forecast)
* Services
  - TODO: stop_outdated_firmware
  - TODO: set_no_warnings / set_acknowledge
  - TODO: set_interaction
  - TODO: set_menu
  - TODO: get_temperature_history


## Install

You can install this custom component by adding this repository ([https://github.com/syssi/xiaomi_cooker](https://github.com/syssi/xiaomi_cooker/)) to [HACS](https://hacs.xyz/) in the settings menu of HACS first. You will find the custom component in the integration menu afterwards, look for 'Xiaomi Mi Electric Rice Cooker Integration'. Alternatively, you can install it manually by copying the custom_component folder to your Home Assistant configuration folder.


## Setup

1. Go to *Settings* > *Devices & services* > *Add integration* and search for `Xiaomi Mi Electric Rice Cooker`.
2. Enter the IP address and the access token of your cooker. The model is detected automatically. The cooker must be reachable during the setup.

Use *Reconfigure* at the menu of the integration if the IP address or the token changes. Repeat the steps to add another cooker.

The state of the cooker is updated every 30 seconds. The interval can be changed (in seconds) at the options of the integration.

### Cooking

1. Select a program: `select.xiaomi_miio_cooker_program`. The other settings are reset to the defaults of the program.
2. Adjust the cooking duration, start delay and auto keep warm if required. A setting is unavailable if it isn't supported by the program.
3. Press the start button: `button.xiaomi_miio_cooker_start`. **The cooker starts heating.** The settings are sent to the cooker at this moment. Changing them doesn't affect a running cooking process.

The start delay is used once and reset afterwards. All models except the `chunmi.cooker.eh1` require that the clock of the cooker matches the time zone of Home Assistant. Use the service `xiaomi_miio_cooker.start` to cook other profiles.

### Migration from YAML

An existing `xiaomi_miio_cooker` configuration is imported automatically. The entity ids don't change. Remove the configuration from your `configuration.yaml` afterwards and restart Home Assistant. All options including `scan_interval` are retained.

### Example

```yaml
# configuration.yaml

# template switch example to start a specific cooking profile
template:
  - switch:
      - name: Xiaomi Miio Cooker
        unique_id: xiaomi_miio_cooker_switch
        state: "{{ is_state('sensor.xiaomi_miio_cooker_mode', 'Running') }}"
        availability: "{{ has_value('sensor.xiaomi_miio_cooker_mode') }}"
        turn_on:
          - action: xiaomi_miio_cooker.start
            data:
              profile: "0001e101000000420000000200a00069030103730000085a020000eb006b040103740000095a0400012d006e0501037400000a5a0401ffff00700601047600000c5a0401052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f0dff826eff691000ff826eff69100069ff5aff000000000000ae94"
        turn_off:
          - action: xiaomi_miio_cooker.stop
```

The profile of the example is made for `chunmi.cooker.normal2`. Profiles are model specific: a cooker may refuse to start if the profile was made for another model. Profiles of other models can be found in the [cooker_profiles.json](https://github.com/rytilahti/python-miio/blob/master/miio/data/cooker_profiles.json) of python-miio.

The service `xiaomi_miio_cooker.start` provides some options to adjust the profile. An option is rejected if it isn't supported by the profile:

- **duration** (*Optional*): The cooking duration in minutes. The duration of the rice programs is fixed.
- **schedule** (*Optional*): The delay in minutes until cooking starts. All models except the `chunmi.cooker.eh1` are programmed with a time of day. For this reason the clock of the cooker must match the time zone of Home Assistant and the meal must be ready within the next 24 hours.
- **auto_keep_warm** (*Optional*): Keep the food warm after cooking.

## Lovelace

```
type: vertical-stack
cards:
  - type: entities
    title: Ricecooker
    state_color: false
    entities:
      - entity: switch.xiaomi_miio_cooker
      - entity: sensor.xiaomi_miio_cooker_duration
      - entity: sensor.xiaomi_miio_cooker_remaining
      - entity: sensor.xiaomi_miio_cooker_mode
        secondary_info: last-changed
      - entity: sensor.xiaomi_miio_cooker_stage_name
        secondary_info: last-changed
      - entity: sensor.xiaomi_miio_cooker_stage_description
      - entity: sensor.xiaomi_miio_cooker_rice_id
      - entity: sensor.xiaomi_miio_cooker_state
        secondary_info: last-changed
      - entity: sensor.xiaomi_miio_cooker_taste
      - entity: sensor.xiaomi_miio_cooker_taste_phase
      - entity: sensor.xiaomi_miio_cooker_temperature
      - entity: sensor.xiaomi_miio_cooker_favorite
      - entity: sensor.xiaomi_miio_cooker_menu
        secondary_info: last-changed
  - type: sensor
    entity: sensor.xiaomi_miio_cooker_remaining
    detail: 2
    hours_to_show: 1
  - type: sensor
    entity: sensor.xiaomi_miio_cooker_temperature
    graph: line
    detail: 2
    hours_to_show: 2
```

![Lovelace card example](lovelace-card-example.png "lovelace card")

If you prefer a button instead of a switch entity you could add a lovelace button card to your dashboard. The profile of the example is made for `chunmi.cooker.normal2`, too:

```
type: button
entity: switch.xiaomi_miio_cooker
tap_action:
  action: call-service
  service: xiaomi_miio_cooker.start
  service_data:
    profile: "010088010001000028000012000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c00089178320600001e8278666e041000826e00690fff96666e0469100082826e0069100069005a00000000000000b267"
hold_action:
  action: more-info
show_icon: true
show_name: true
icon: 'mdi:cake'
name: Baking Cake
icon_height: 40px
show_state: true
```

The `entity` is required to show the state of the cooker and to change the color of the icon while cooking. All buttons which use the same switch show the same state, regardless of the started profile.

![Lovelace button to start cooking](lovelace-button-start-cooking.png "lovelace button")

## Advanced Setup Example (only chunmi.cooker.eh1) [WIP]
The following is an advanced example for a configuration of chunmi.cooker.eh1 supporting the following:

- Show current cooker status: mode, temp, cooking time
- Start the cooker
  - with cooking profile selection
  - with optional schedule
- Stop the cooker

![Lovelace button to start cooking](lovelace_advanced_example_multi_cooker_0.png "Multi Cooker Example")
![Lovelace button to start cooking](lovelace_advanced_example_multi_cooker_1.png "Multi Cooker Example")

```yaml
# lovelace
type: vertical-stack
title: Multi Cooker
cards:
  - type: entities
    state_color: false
    entities:
      - entity: sensor.xiaomi_miio_cooker_mode
      - entity: sensor.xiaomi_miio_cooker_temperature
      - entity: sensor.cooker_time_remaining
        name: Remaining Cooking Time
  - type: conditional
    conditions:
      - entity: sensor.xiaomi_miio_cooker_mode
        state_not: Waiting
      - entity: sensor.xiaomi_miio_cooker_mode
        state_not: Unknown
      - entity: sensor.xiaomi_miio_cooker_mode
        state_not: unavailable
    card:
      type: horizontal-stack
      cards:
        - type: entities
          entities:
            - entity: sensor.xiaomi_miio_cooker_menu
          show_header_toggle: true
        - type: button
          tap_action:
            action: call-service
            service: script.rice_cooker_stop
          show_icon: true
          name: Stop Cooking
          show_state: false
          icon: 'mdi:gesture-tap'
          icon_height: 40px
  - type: conditional
    conditions:
      - entity: sensor.xiaomi_miio_cooker_mode
        state: Waiting
    card:
      type: horizontal-stack
      cards:
        - type: entities
          entities:
            - entity: input_select.cooker_programm
          show_header_toggle: true
        - type: button
          tap_action:
            action: call-service
            service: script.rice_cooker_start
          show_icon: true
          name: Start Cooking
          show_state: false
          show_name: true
          icon: 'mdi:gesture-tap'
          icon_height: 40px
  - type: conditional
    conditions:
      - entity: sensor.xiaomi_miio_cooker_mode
        state: Waiting
    card:
      type: entities
      entities:
        - entity: input_boolean.rice_cooker_schedule
  - type: conditional
    conditions:
      - entity: input_boolean.rice_cooker_schedule
        state: 'on'
    card:
      type: entities
      entities:
        - entity: input_datetime.rice_cooker_schedule_time
```

```yaml
# configuration.yaml
template:
  - sensor:
      - name: Cooker time remaining
        unique_id: cooker_time_remaining
        icon: mdi:clock-outline
        availability: "{{ has_value('sensor.xiaomi_miio_cooker_remaining') }}"
        state: >
          {% if is_state('sensor.xiaomi_miio_cooker_mode', 'Waiting') %}
            0:00
          {% else %}
            {% set remaining = states('sensor.xiaomi_miio_cooker_remaining') | int(0) %}
            {{ '%02d:%02d' % (remaining // 60, remaining % 60) }}
          {% endif %}
input_datetime:
  rice_cooker_schedule_time:
    name: Time
    has_time: true
    has_date: true
input_boolean:
  rice_cooker_schedule:
    name: Schedule
input_select:
    cooker_programm:
      name: Modus
      options:
        - Fine Rice
        - Quick Rice
        - Congee
        - Keep warm
        - Cake
      initial: Fine Rice
      icon: mdi:menu
```

```yaml
# scripts.yaml
rice_cooker_start:
  alias: StartRiceCooker
  sequence:
  - service: xiaomi_miio_cooker.start
    data:
      schedule: |
        {% if is_state('input_boolean.rice_cooker_schedule', 'on') %}
          {{ ((state_attr('input_datetime.rice_cooker_schedule_time', 'timestamp') - now().timestamp()) / 60) | int }}
        {% else %}
          0
        {% endif %}
      profile: |
        {{
          {
            "Fine Rice": "02010000000001e101000000000000800101050814000000002091827d7800050091822d781c0a0091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000091827d7800000091827d7800ffff91826078ff0100490366780701086c0078090301af540266780801086c00780a02023c5701667b0e010a71007a0d02ffff5701667b0f010a73007d0d032005000000000000000000000000000000cf53",
            "Quick Rice": "02010100000002e100280000000000800101050614000000002091827d7800000091823c7820000091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000082827d7800000091827d7800ffff91826078ff0164490366780701086c007409030200540266780801086c00760a0202785701667b0e010a7100780a02ffff5701667b0f010a73007b0a032005000000000000000000000000000000ddba",
            "Congee": "02010200000003e2011e0400002800800101050614000000002091827d7800000091827d7800000091827d78001e0091ff877820ffff91827d78001e0091ff8278ffffff91828278001e0091828278060f0091827d7804000091827d7800000091827d780001f54e0255261802062a0482030002eb4e0255261802062a04820300032d4e0252261802062c04820501ffff4e0152241802062c0482050120000000000000000000000000000000009ce2",
            "Cake": "02010400000afe8801000100003700000100000000000000002091827d7800000091827d7800000091827d78001e0066787d7816000091827d7800000091826e7800000091827d7800000091826e7810ffff918266780a000091827d7800000091827d78000000000078821400108714780300000000007882140010871478030000000000788214001087147a050100000000788214001087147d05012000000000000000000000000000000000aa25",
            "Keep warm": "020103000000040c00001800000100800100000000000000002091827d7800000091827d7800000091827d78000000915a7d7820000091827d7800000091826e78ff000091827d7800000091826e7810000091826e7810000091827d7800000091827d780000a082007882140010871478030000eb820078821400108714780300012d8200788214001087147a0501ffff8200788214001087147d0501200000000000000000000000000000000090e5"
          }[states('input_select.cooker_programm')]
        }}
  - service: input_boolean.turn_off
    data: {}
    entity_id: input_boolean.rice_cooker_schedule
  mode: single
rice_cooker_stop:
  alias: StopRiceCooker
  sequence:
  - service: xiaomi_miio_cooker.stop
```

## Debugging

If the custom component doesn't work out of the box for your device please update your configuration to increase the log level:

```
logger:
  default: warn
  logs:
    custom_components.xiaomi_miio_cooker: debug
    miio: debug
```

## Platform services

#### Service `xiaomi_miio_cooker.start`

Start cooking a profile. Select the device if there is more than one cooker:

```yaml
action: xiaomi_miio_cooker.start
data:
  device_id: 1234567890abcdef1234567890abcdef
  profile: "..."
```

| Service data attribute    | Optional | Description                                                          |
|---------------------------|----------|----------------------------------------------------------------------|
| `device_id`               |      yes | Cooker(s) to start. Required if there is more than one cooker.       |
| `profile`                 |       no | Profile data which describes the temperature curve.                  |

Some cooking profile examples: https://raw.githubusercontent.com/rytilahti/python-miio/master/miio/data/cooker_profiles.json

- `MODEL_PRESSURE`: `chunmi.cooker.press1`, `chunmi.cooker.press2`
- `MODEL_NORMAL_GROUP1`: `chunmi.cooker.normal2`, `chunmi.cooker.normal5`
- `MODEL_NORMAL_GROUP2`: `chunmi.cooker.normal3`, `chunmi.cooker.normal4`

#### Service `xiaomi_miio_cooker.stop`

Stop the cooking process.

| Service data attribute    | Optional | Description                                                          |
|---------------------------|----------|----------------------------------------------------------------------|
| `device_id`               |      yes | Cooker(s) to stop. All cookers are stopped if omitted.               |
