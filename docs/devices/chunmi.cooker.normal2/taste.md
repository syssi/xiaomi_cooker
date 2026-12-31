# chunmi.cooker.normal2 – Effect of the taste on the cooking process

Measured on 2026-12-30 at a `chunmi.cooker.normal2` (firmware 1.2.8, MCU 0026) for
[#189](https://github.com/syssi/xiaomi_cooker/pull/189).

## Summary

- **The heating curve decides how the rice is cooked.** The time of absorbing water at 60 °C is byte 71 of the profile:
  18 minutes (soft) and 12 minutes (rigid) were measured as requested.
- **Byte 7 is only the displayed taste as far as it was measured.** It neither changed the time of any stage nor the
  temperatures. The cooker reports the value unmodified while cooking, even an undefined one.
- The integration has to send both: byte 7 to show the taste and the values of the heating curve to change the hardness.

Limits: a single cooker, a single run per combination, 1 liter of water without rice. See [open questions](#open-questions).

## Question

The program fine rice provides a taste (hardness of the rice). The integration used to change byte 7 of the profile only.
Does it have an effect, or do the values of the heating curve?

| Taste | Byte 7 | Bytes 22, 36, 50, 64 | Byte 71 |
|---|---|---|---|
| Soft | 33 | 12, 13, 14, 14 | 18 |
| Moderate | 66 | 8, 9, 10, 12 | 15 |
| Rigid | 100 | 6, 7, 8, 10 | 12 |

## Method

- Program fine rice with a valid checksum. Auto keep warm was disabled, the other bytes were left unmodified.
- 1 liter of cold water in the inner pot, lid closed, no rice. Fresh water was used for the runs A, B, C and E.
  Run D used the water of the test of the undefined value, which was stopped after 24 seconds at 27 °C.
- The state was requested by `get_prop ["all"]` about every 5 seconds. A stage may therefore begin up to about
  5 seconds earlier than recorded: differences up to 0.2 minutes aren't significant.
- The stage is byte 0 and the reported taste is byte 3 of the property `stage`.
- The runs A to C were stopped as soon as the water was heated up after absorbing water. The runs D and E ended by
  themselves.

| Run | Byte 7 | Heating curve | Start temperature | Samples | Failed requests | End |
|---|---|---|---|---|---|---|
| A | 33 (soft) | soft | 21 °C | 304 | 0 | After absorbing water |
| B | 100 (rigid) | rigid | 32 °C | 241 | 0 | After absorbing water |
| C | 33 (soft) | rigid | 23 °C | 233 | 0 | After absorbing water |
| D | 33 (soft) | moderate | 27 °C | 597 | 0 | Complete |
| E | 100 (rigid) | moderate | 28 °C | 592 | 3 | Complete |

## Results

### Which value changes the time of absorbing water?

| Stage | Name | Run A | Run B | Run C |
|---|---|---|---|---|
| `00` | Start | 0.5 min | 0.5 min | 0.5 min |
| `01` | Hold 45 °C | 5.0 min | 5.0 min | 5.0 min |
| `02` | Absorb water, hold 60 °C | 18.0 min | 12.0 min | 12.0 min |
| `03` | Heat up | 3.2 min | 3.5 min | 3.3 min |

Run A and B differ in both values, so they only show that there is an effect. Run C is the decisive one: byte 7 of run A and
the heating curve of run B result in the time of run B. The different start temperatures didn't change the time of the
stages `01` and `02`.

### Does byte 7 change a later stage?

| Stage | Name | Run D | Run E |
|---|---|---|---|
| `00` | Start | 0.5 min | 0.5 min |
| `01` | Hold 45 °C | 5.0 min | 5.0 min |
| `02` | Absorb water, hold 60 °C | 15.1 min | 15.0 min |
| `03` | Heat up | 3.1 min | 3.2 min |
| `04` | Boil | 1.9 min | 2.0 min |
| `05` | Boil | 5.0 min | 5.0 min |
| `06` | Boil | 1.0 min | 1.0 min |
| `07` | Gelatinization | 13.0 min | 13.0 min |
| `0a` | Slow fire | 8.0 min | 8.0 min |
| | **Total until idle** | **52.9 min** | **52.7 min** |

Stage `0b` follows stage `0a` for some seconds only and is included there. Average temperatures:

| Stage | Run D | Run E |
|---|---|---|
| `01` | 44.8 °C | 44.8 °C |
| `02` | 61.2 °C | 61.2 °C |
| `03` | 91.1 °C | 89.6 °C |
| `04` | 93.0 °C | 93.0 °C |
| `05` | 89.6 °C | 89.7 °C |
| `06` | 89.0 °C | 89.0 °C |
| `07` | 89.7 °C | 90.1 °C |
| `0a` | 81.8 °C | 82.3 °C |

There is no significant difference. The one of stage `03` is explained by the steep rise of the temperature and the few
samples of this short stage.

### Is byte 7 reported unmodified?

A profile with the undefined value 50 was started and stopped after 24 seconds. The cooker accepted it and reported 50
(`00000032ff`) in all 4 samples. The sent value was reported in all samples of the runs A to E while cooking, too.

## Open questions

- The effect of the bytes 22, 36, 50 and 64. They may belong to a later stage, which wasn't
  reached by the runs with a soft or rigid curve.
- The difference in the taste of real rice.
- Other amounts of water and other models. The `chunmi.cooker.normal1`, `normal3`, `normal4`, `normal5`, `najpn1` and
  `naeg1` use the same moderate values but weren't measured.

A complete run with the soft and the rigid curve would answer the first one.

## Measured temperatures

Current temperature in °C (byte 14 of the property `custom`), closest sample to each minute after the start:

| Minute | A | B | C | D | E |
|---|---|---|---|---|---|
| 0 | 20 | 31 | 23 | 26 | 28 |
| 1 | 32 | 41 | 34 | 38 | 38 |
| 2 | 47 | 46 | 46 | 47 | 47 |
| 3 | 45 | 45 | 45 | 45 | 45 |
| 4 | 45 | 47 | 46 | 46 | 45 |
| 5 | 47 | 45 | 48 | 46 | 45 |
| 6 | 55 | 55 | 55 | 56 | 55 |
| 7 | 62 | 62 | 61 | 62 | 62 |
| 8 | 60 | 60 | 62 | 60 | 60 |
| 9 | 61 | 61 | 61 | 61 | 61 |
| 10 | 63 | 63 | 62 | 60 | 60 |
| 11 | 60 | 63 | 63 | 63 | 61 |
| 12 | 60 | 61 | 60 | 60 | 61 |
| 13 | 61 | 61 | 60 | 60 | 63 |
| 14 | 61 | 61 | 62 | 61 | 64 |
| 15 | 61 | 63 | 61 | 61 | 63 |
| 16 | 62 | 61 | 61 | 62 | 61 |
| 17 | 62 | 63 | 61 | 62 | 61 |
| 18 | 61 | 76 | 76 | 61 | 63 |
| 19 | 62 | 89 | 89 | 61 | 63 |
| 20 | 63 | 99 | 99 | 63 | 62 |
| 21 | 63 | 106 | 106 | 76 | 77 |
| 22 | 63 |  |  | 91 | 90 |
| 23 | 61 |  |  | 99 | 100 |
| 24 | 76 |  |  | 101 | 98 |
| 25 | 91 |  |  | 91 | 89 |
| 26 | 101 |  |  | 89 | 90 |
| 27 | 105 |  |  | 90 | 89 |
| 28 |  |  |  | 90 | 89 |
| 29 |  |  |  | 90 | 91 |
| 30 |  |  |  | 89 | 91 |
| 31 |  |  |  | 89 | 89 |
| 32 |  |  |  | 89 | 90 |
| 33 |  |  |  | 90 | 89 |
| 34 |  |  |  | 90 | 90 |
| 35 |  |  |  | 89 | 91 |
| 36 |  |  |  | 89 | 90 |
| 37 |  |  |  | 90 | 89 |
| 38 |  |  |  | 89 | 90 |
| 39 |  |  |  | 89 | 90 |
| 40 |  |  |  | 90 | 91 |
| 41 |  |  |  | 91 | 90 |
| 42 |  |  |  | 90 | 90 |
| 43 |  |  |  | 90 | 91 |
| 44 |  |  |  | 90 | 91 |
| 45 |  |  |  | 88 | 88 |
| 46 |  |  |  | 84 | 85 |
| 47 |  |  |  | 83 | 83 |
| 48 |  |  |  | 82 | 82 |
| 49 |  |  |  | 81 | 81 |
| 50 |  |  |  | 80 | 81 |
| 51 |  |  |  | 80 | 80 |
| 52 |  |  |  | 79 | 80 |
