# Rawji

Alternative to **Fujifim X-Raw Studio** for Linux users.

<div align="center">
  <img src="https://github.com/user-attachments/assets/c16513c0-7061-46bb-bfc2-a1fbb453349e" alt="Film Simulation Comparison" width="800">
</div>

Convert Fujifilm RAF files to JPEG using your camera's built-in processor via
USB. Apply complete Fujifilm recipes with full control over film simulations,
exposure, tone curve, and more!

- **All Film Simulations** - Provia, Velvia, Acros, Classic Chrome, Eterna, and more
- **Complete Tone Control** - Sharpness, Highlights, Shadows, Color/Saturation
- **Exposure Adjustment** - -2.0 to +3.0 EV in 1/3 stops (honored range)
- **Dynamic Range** - DR100, DR200, DR400, up to the DR the photo was shot with
- **White Balance** - Full control including temperature and RGB shift

## GUI

[grawji](https://github.com/p5k369/grawji) is a GTK4 frontend for rawji with
live recipe previews rendered by the camera engine.

## Requirements

- **Camera**: Fujifilm X-series camera with USB RAW conversion support (X-T20, X-T30, X-T3, X-T4, X-H1, X-Pro3, etc.)
- **Python**: 3.7 or newer
- **PyUSB**: USB library for Python
- **Operating System**: Linux (tested), macOS (tested, see [macOS](#macos)), Windows (untested)

## Installation

With Nix:

```bash
nix run github:pinpox/rawji -- input.RAF output.jpg
```

With pip:

```bash
pip install git+https://github.com/pinpox/rawji
```

### macOS

Install libusb with Homebrew. On Apple Silicon it lands in
`/opt/homebrew/lib`, which pyusb before 1.3.0 only searches when Python
itself comes from Homebrew. With another Python (Xcode Command Line Tools,
python.org, …) and an older pyusb, rawji fails with `NoBackendError`: use
pyusb 1.3.0 or newer (needs Python 3.9) or set
`DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`.

```bash
brew install libusb
pip install git+https://github.com/pinpox/rawji
```

macOS's `ptpcamerad` claims the camera as soon as it is connected, and
rawji then fails with "Access denied". Stop it right before each run; it
restarts on its own:

```bash
killall -9 ptpcamerad; rawji input.RAF output.jpg
```

## Camera Setup

1. Turn on your Fujifilm camera
2. Navigate to: **MENU → SET UP → CONNECTION SETTING → USB MODE**
3. Select: **USB RAW CONV./BACKUP RESTORE**
4. Connect camera to computer via USB

> **Note:** the camera only converts RAF files that were **shot by that same camera body**. Feeding a RAF from a different body (or model) is rejected with PTP error `0x2002`.

## Usage

Basic conversion:

```bash
rawji input.RAF output.jpg
```

On bodies with a verified camera profile layout (X-T3, X-T30, X-T5, X-E5, X100F)
settings you don't pass keep their as-shot values (film simulation, WB
shift, tone, …). Other bodies still use fixed defaults (Provia, no WB
shift, …) until their profile layout is verified;
`rawji input.RAF out.jpg --dump-profile` prints it, please share the
output in an issue.

Apply a complete Fujifilm Recipe (Reggie's Portra):

```bash
rawji photo.RAF converted.jpg \
    --film-sim=classicchrome \
    --highlights=-1 \
    --shadows=-1 \
    --color=+2 \
    --sharpness=-2 \
    --nr=-4 \
    --grain=weak \
    --color-chrome=strong \
    --wb-shift-r=+2 \
    --wb-shift-b=-4 \
    --exposure=+0.7
```

### Film Simulation Options

- `provia` - Standard (balanced, neutral)
- `velvia` - Vivid (saturated colors, high contrast)
- `astia` - Soft (gentle colors)
- `classic-chrome` - Muted, vintage look
- `classic-neg` - Classic Negative (film-print look)
- `nostalgic-neg` - Nostalgic Negative (warm, amber look)
- `reala-ace` - Reala Ace (faithful color, hard tonality)
- `pronegh` / `pronegstd` - PRO Neg (for portraits)
- `acros` / `acros-ye` / `acros-r` / `acros-g` - B&W variations
- `monochrome` / `sepia` - Standard B&W and sepia
- `eterna` / `eterna-bleach` - Cinema-like colors

A film simulation must exist on the camera doing the conversion. The
engine renders unknown codes as Provia.

### Batch Conversion

Apply one recipe to many RAFs by passing several inputs and a directory
as output:

```bash
rawji *.RAF converted/ --film-sim=velvia --grain=weak
```

### White Balance Options

- `asshot` - Keep the RAF's own white balance (default when unset)
- `auto` - Automatic white balance
- `daylight` - Daylight
- `shade` - Shade
- `incandescent` - Incandescent / tungsten
- `fluorescent1` / `fluorescent2` / `fluorescent3` - Fluorescent
- `underwater` - Underwater
- `temperature` - Manual color temperature, set the value with `--wb-temp`
- `custom1` / `custom2` / `custom3` - Custom presets measured on the camera

Any preset can be fine-tuned with `--wb-shift-r` and `--wb-shift-b`. The
manual `temperature` mode takes any value from 2500 to 10000 K (in 10 K steps)
on newer bodies (X-Pro3, X100V, X-T4, X-S10, X-E4, X-T30 II and later, GFX100S
and later). Older bodies (X-T3, X-T30, X-H1, X100F, …) honor only 31 Kelvin
presets, so rawji rounds to the nearest one.

### Parameter Reference

| Parameter             | Range                          | Description                                          |
|-----------------------|--------------------------------|------------------------------------------------------|
| `--film-sim`          | See above                      | Film simulation mode                                 |
| `--exposure`          | -2.0 to +3.0                   | Exposure bias in EV (1/3 stops)                      |
| `--highlights`        | -2 to +4                       | Highlight tone adjustment                            |
| `--shadows`           | -2 to +4                       | Shadow tone (X-T30: -2 to +4)                        |
| `--sharpness`         | -4 to +4                       | Sharpness (-4=soft, +4=hard)                         |
| `--color`             | -4 to +4                       | Color saturation/intensity                           |
| `--nr`                | -4 to +4                       | Noise reduction                                      |
| `--clarity`           | -5 to +5                       | Clarity (newer bodies only)                          |
| `--grain`             | off/weak/strong                | Film grain effect                                    |
| `--grain-size`        | small/large                    | Grain size                                           |
| `--color-chrome`      | off/weak/strong                | Color chrome effect                                  |
| `--color-chrome-blue` | off/weak/strong                | Color chrome FX blue                                 |
| `--smooth-skin`       | off/weak/strong                | Smooth skin effect                                   |
| `--dynamic-range`     | 100/200/400                    | Dynamic range, max as-shot DR                        |
| `--d-range-priority`  | off/weak/strong                | D-Range Priority                                     |
| `--lens-modulation`   | on/off                         | Lens Modulation Optimizer                            |
| `--tele-converter`    | on/off                         | Digital Tele-Converter (see below)                   |
| `--white-balance`     | See above                      | White balance mode                                   |
| `--wb-shift-r`        | -9 to +9                       | WB shift, red-cyan axis                              |
| `--wb-shift-b`        | -9 to +9                       | WB shift, blue-yellow axis                           |
| `--wb-temp`           | 2500 to 10000 K                | Kelvin (needs `temperature`)                         |
| `--mono-wc`           | ±9 / ±18 (see below)           | Mono warm-cool (Monochrome/ACROS sims)               |
| `--mono-mg`           | ±18 (see below)                | Mono magenta-green (Monochrome/ACROS sims)           |
| `--thumbnail`         | flag                           | Small fast preview (~40 KB)                          |
| `--file-type`         | jpeg/tiff-8bit/tiff-16bit/heif | Output format                                        |
| `--clear-leftovers`   | flag                           | Delete outputs an interrupted run left on the camera |
| `--dump-profile`      | flag                           | Print the camera profile for the RAF, no conversion  |

Monochrome toning (`--mono-wc`, `--mono-mg`) applies to the Monochrome and
ACROS simulations and their filter variants. The X-T3, X-T30 and GFX100
(before firmware 4.00) have only the warm–cool axis, from -9 to +9. The X-Pro3,
X100V, X-T4, X-S10 and later bodies have both axes, from -18 to +18 where
tested (X-T50, X-H2, X-S10, GFX100S); the later GFX models also have both
axes ([fujifilm-ptp-reference](https://github.com/zgrimz/fujifilm-ptp-reference/blob/main/docs/03-encodings.md#0xd193--0xd194-monochromatic-color)).

`--tele-converter` turns the Digital Tele-Converter crop a photo was shot
with on or off. The factor (1.4x or 2x) is fixed when shooting, so `off`
restores the full frame but a different factor can't be chosen. Verified on
the X-T5.

If a conversion is interrupted (Ctrl-C, timeout, crash), its output can stay
on the camera and make it answer every new conversion with "busy" (`0x2019`),
even after reconnecting. `--clear-leftovers` deletes such outputs before
converting. It only deletes JPEG/TIFF objects and keeps anything else; on the
X-T30, photos on the memory card aren't listed in this USB mode at all.

## Examples

### Kodak Tri-X 400 Recipe
```bash
rawji input.RAF output.jpg \
    --film-sim=acros-ye \
    --exposure=+0.33 \
    --highlights=0 \
    --shadows=+3 \
    --sharpness=+1
```

### Fuji Velvia 50 Recipe
```bash
rawji input.RAF output.jpg \
    --film-sim=velvia \
    --highlights=+1 \
    --shadows=+1 \
    --color=+2 \
    --sharpness=+2
```

### Classic Chrome Portrait
```bash
rawji input.RAF output.jpg \
    --film-sim=classic-chrome \
    --highlights=+1 \
    --shadows=-1 \
    --color=-2 \
    --sharpness=-1
```

### Vintage Film Look with Grain
```bash
rawji input.RAF output.jpg \
    --film-sim=classic-chrome \
    --grain=strong \
    --color-chrome=weak \
    --highlights=+2 \
    --shadows=-1
```

The entire process takes ~2-5 seconds per image.

## Cameras tested

- Fujifilm X-T30
- Fujifilm X100F
- Fujifilm X-T3
- Fujifilm X-T5 (on macOS)
- Fujifilm X-E5

## Credits & Acknowledgments

Based on reverse-engineering:
- [petabyt/fudge](https://github.com/petabyt/fudge) - X RAW STUDIO clone
- [libgphoto2](https://github.com/gphoto/libgphoto2) - PTP protocol
- **d185 binary profile format** - 628-byte standard format works across all cameras
- **Tone values use ×10 encoding** - discovered through analysis
- The original X-Raw studio MacOS executable

Special thanks to:
- **petabyt** - For fudge and extensive PTP research
- **gphoto2 team** - For PTP protocol implementation
- **Fujifilm community** - For film simulation recipes
- **[zgrimz/fujifilm-ptp-reference](https://github.com/zgrimz/fujifilm-ptp-reference)** -
  For its evidence-tagged protocol reference, which led to several fixes
  (dynamic range cap, leftover outputs, IOPCode, monochrome ranges)
- **[ILFforever/fujifilm-ptp-recipes](https://github.com/ILFforever/fujifilm-ptp-recipes)** -
  For decoding X RAW Studio's per-model capability table, used for Kelvin
  support
