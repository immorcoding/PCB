| Part | Nets | Package | Tool's reason | Blocking parts (first 4) | Blocking vias (first 4) |
|---|---|---|---|---|---|
| C26 | DDR_VREFOUT / GND | 0402 | room: another capacitor | C25 C63 C60 C61 | USB_AVDD_1V8 P9; VCC_3V3 P10; USB_AVDD_0V9 R8; DDR_VREFOUT P8 |
| C59 | MIPI_AVDD_1V8 / GND | 0201 | ball: its positions banned for ball Y14 (they closed its way out) (1 position of its type banned for balls) | C56 C57 C58 C55 | MIPI_AVDD_0V9 W15; MIPI_AVDD_0V9 W14; GND W13; GND AA15 |
| C92 | VDDA0V9_IMAGE / GND | 0402 | room: another capacitor | C90 C54 C66 R8 | VCCA1V8_IMAGE W18; GND V16; GND U17; VDDA0V9_IMAGE V17+V18 |
| C95 | VDDA0V9_PMU / GND | 0201 | ball: its positions banned for ball V21 (they closed its way out) (1 position of its type banned for balls) | C94 C98 R8 C66 | SDMMC0_DET Y22; VCCA1V8_IMAGE W18; GND V20; VDDA0V9_PMU V21 |
| C102 | VDDA_0V9 / GND | 0402 | room: another capacitor | C99 C98 C94 C101 | GND V20; GND V22; GND T19; VDDA0V9_PMU V19 |
