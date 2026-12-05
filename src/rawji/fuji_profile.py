#!/usr/bin/env python3
"""
Fujifilm RAW Conversion - D185 Profile Handler

CRITICAL FINDINGS:
- X-T30 ACCEPTS the 628-byte STANDARD format (not just its native 605-byte format!)
- ALL parameters work when using standard format with offset 0x201
- Tone parameters use value*10 encoding (FP_PLUS_4=40, FP_MIN_2=-20)
- X-T30 shadow tone range is +4 to -2 (not -4!)

Based on: docs/fudge/lib/fp/src/d185.c and docs/fudge/lib/fp/src/fp.h
"""

import struct
from typing import Dict, Optional

from .fuji_enums import FileType, LensModulationOpt, WhiteBalance

_FILE_TYPE_CODES = {int(member) for member in FileType}

# ==============================================================================
# Profile Format Constants
# ==============================================================================

PROFILE_SIZE_STANDARD = 632  # 0x201 (513) + 29*4 (116) = 629, round to 632
NUM_PARAMS = 29
PROFILE_PARAMS_OFFSET = 0x201  # Standard format offset (513)
DEFAULT_IOPCODE = "FF159502"  # X-T30; used when the camera's isn't readable

# Profile sizes whose slot order is verified to match PARAM_INDEX, so the
# as-shot values can be reused (601: X100F, 605: X-T3/X-T30, 625: X-T5,
# 629: X-E5).
# Other bodies may return a different order (cf. fudge's fp.h layout in
# fuji_enums.PROFILE_PARAM_INDEX) and keep the fixed defaults until a dump
# from one confirms the layout.
AS_SHOT_PROFILE_SIZES = {601, 605, 625, 629}

# Parameter value encoding (from fp.h)
# Tone parameters use value * 10 encoding:
#   +4 → 40 (FP_PLUS_4)
#   +2 → 20 (FP_PLUS_2)
#    0 → 0  (FP_ZERO)
#   -2 → -20 (FP_MIN_2) = 0xFFFFFFEC
#   -4 → -40 (FP_MIN_4) = 0xFFFFFFD8

def encode_tone_value(value: int) -> int:
    """Encode tone parameter value (multiply by 10)"""
    return value * 10

def decode_tone_value(encoded: int) -> int:
    """Decode tone parameter value (divide by 10)"""
    # Handle negative values (two's complement)
    if encoded > 0x7FFFFFFF:
        encoded = encoded - 0x100000000
    return encoded // 10

NOISE_REDUCTION_CODES = {
    4: 0x5000,
    3: 0x6000,
    2: 0x0,
    1: 0x1000,
    0: 0x2000,
    -1: 0x3000,
    -2: 0x4000,
    -3: 0x7000,
    -4: 0x8000,
}
_NOISE_REDUCTION_LEVELS = {
    code: level for level, code in NOISE_REDUCTION_CODES.items()
}

def encode_noise_reduction(level: int) -> int:
    """Encode a noise-reduction level (-4 to +4) to its d185 code"""
    try:
        return NOISE_REDUCTION_CODES[level]
    except KeyError:
        raise ValueError(
            f"NoiseReduction out of range: {level} (must be -4 to +4)"
        )

def decode_noise_reduction(code: int) -> int:
    """Decode a d185 noise-reduction code to a level (0 if unrecognised)"""
    return _NOISE_REDUCTION_LEVELS.get(code, 0)

def read_iopcode_string(profile: bytes) -> Optional[str]:
    """Read the IOPCode string (e.g. 'FF159502') from a profile header."""
    if len(profile) <= 3:
        return None
    char_count = profile[2]
    chars = []
    offset = 3
    for _ in range(max(0, char_count)):
        if offset + 2 > len(profile):
            return None
        code = struct.unpack_from('<H', profile, offset)[0]
        offset += 2
        if code == 0:
            break
        chars.append(chr(code))
    return ''.join(chars) or None

def read_iopcode(profile: bytes) -> Optional[int]:
    """Read the IOPCode (processor id) from a profile header, or None."""
    iopcode = read_iopcode_string(profile)
    try:
        return int(iopcode, 16) if iopcode else None
    except ValueError:
        return None

def read_as_shot_dynamic_range(profile: bytes) -> Optional[int]:
    """
    Dynamic range (100/200/400) the camera reports for the loaded RAF.

    The DynamicRange slot sits at the same offset in every body's profile
    (fujifilm-ptp-reference, ch. 6); a DR Auto shot reports the DR the
    camera chose. Returns None if the slot is missing or holds anything else.
    """
    index = PARAM_INDEX['DynamicRange']
    offset = PROFILE_PARAMS_OFFSET + index * 4
    if len(profile) < offset + 4 or struct.unpack_from('<H', profile, 0)[0] <= index:
        return None
    value = struct.unpack_from('<i', profile, offset)[0]
    return value if value in (100, 200, 400) else None

# ==============================================================================
# Profile Parameter Indices (Standard Format)
# ==============================================================================

PARAM_INDEX = {
    'ShootingCondition': 0,
    'FileType': 1,
    'ImageSize': 2,
    'ImageQuality': 3,
    'ExposureBias': 4,
    'DynamicRange': 5,
    'WideDRange': 6,          # D-Range Priority: 0=Off, 1=Weak, 2=Strong
    'FilmSimulation': 7,      # ← Film sim works!
    'GrainEffect': 8,
    'ColorChromeEffect': 9,
    'WBShootCond': 10,
    'WhiteBalance': 11,
    'WBShiftR': 12,
    'WBShiftB': 13,
    'WBColorTemp': 14,
    'HighlightTone': 15,      # ← Works with *10 encoding!
    'ShadowTone': 16,         # ← Works with *10 encoding! (X-T30: -2 to +4)
    'Color': 17,              # ← Works with *10 encoding!
    'Sharpness': 18,          # ← Works with *10 encoding!
    'NoiseReduction': 19,     # ← NOT *10 (see encode_noise_reduction)
    'LensModulationOpt': 20,  # 1=On, 2=Off
    'ColorSpace': 21,
    'BlackImageTone': 22,
    'SmoothSkinEffect': 23,
    'ColorChromeBlue': 24,
    'MonochromaticColorRG': 25,
    'Clarity': 26,            # *10 encoding
    'DigitalTeleConv': 27,    # 1=On (crop as shot), 2=Off
    'Reserved28': 28,
}

# Inverse mapping
INDEX_TO_PARAM = {v: k for k, v in PARAM_INDEX.items()}

# Parameters that use *10 encoding
TONE_PARAMS = {
    'HighlightTone', 'ShadowTone', 'Color', 'Sharpness', 'Clarity',
    'BlackImageTone', 'MonochromaticColorRG',
}

# ==============================================================================
# Profile Creation
# ==============================================================================

def create_profile_from_camera(
    camera_profile: bytes,
    changes: Dict[str, int],
    iopcode: Optional[str] = None
) -> bytes:
    """
    Create 628-byte standard format profile from camera's profile + changes

    For profile sizes in AS_SHOT_PROFILE_SIZES, slots the camera's profile
    carries keep their as-shot values; the defaults below fill the rest.
    Any other profile gets the defaults only.

    Args:
        camera_profile: Profile the camera returned for the loaded RAF
        changes: Parameter changes (user-friendly values, will be encoded)
        iopcode: Camera IOPCode; by default the one in camera_profile, as X RAW
            Studio writes it, else FF159502 (X-T30)

    Returns:
        628-byte standard format profile ready to send to camera
    """
    if iopcode is None:
        iopcode = read_iopcode_string(camera_profile)
        if not (iopcode and iopcode.isalnum() and len(iopcode) <= 16):
            iopcode = DEFAULT_IOPCODE

    # Create buffer
    profile = bytearray(PROFILE_SIZE_STANDARD)

    # Header: n_props = 0x1d (29)
    struct.pack_into('<H', profile, 0, NUM_PARAMS)

    # IOPCode string (wide char, null-terminated)
    offset = 2
    struct.pack_into('<B', profile, offset, len(iopcode) + 1)
    offset += 1

    for c in iopcode:
        struct.pack_into('<H', profile, offset, ord(c))
        offset += 2

    struct.pack_into('<H', profile, offset, 0)  # null terminator
    offset += 2

    # Pad to 0x201 (513)
    while offset < PROFILE_PARAMS_OFFSET:
        profile[offset] = 0
        offset += 1

    # Fallback values (encoded) for slots the camera's profile lacks
    # (from get_prop() in d185.c)
    default_params = {
        'ShootingCondition': 0x2,
        'FileType': 0x7,
        'ImageSize': 0x7,        # L 3:2
        'ImageQuality': 0x2,     # Fine
        'ExposureBias': 0,
        'DynamicRange': 100,     # DR100
        'WideDRange': 0,
        'FilmSimulation': 0x1,   # Provia (default)
        'GrainEffect': 0,
        'ColorChromeEffect': 0,
        'WBShootCond': 0,
        'WhiteBalance': 0,       # AsShot
        'WBShiftR': 0,
        'WBShiftB': 0,
        'WBColorTemp': 0,
        'HighlightTone': 0,
        'ShadowTone': 0,
        'Color': 0,
        'Sharpness': 0,
        'NoiseReduction': encode_noise_reduction(0),
        'LensModulationOpt': int(LensModulationOpt.On),  # 0 renders as Off
        'ColorSpace': 0,
        'BlackImageTone': 0,
        'SmoothSkinEffect': 0,
        'ColorChromeBlue': 0,
        'MonochromaticColorRG': 0,
        'Clarity': 0,
        'DigitalTeleConv': 0,    # renders as Off
        'Reserved28': 0,
    }

    # Encode the user's changes: tone parameters *10, NoiseReduction via
    # its own code table. As-shot values are already encoded.
    encoded_changes = dict(changes)
    for param_name in TONE_PARAMS & encoded_changes.keys():
        encoded_changes[param_name] = encode_tone_value(
            encoded_changes[param_name]
        )
    if 'NoiseReduction' in encoded_changes:
        encoded_changes['NoiseReduction'] = encode_noise_reduction(
            encoded_changes['NoiseReduction']
        )

    as_shot = (read_raw_params(camera_profile)
               if len(camera_profile) in AS_SHOT_PROFILE_SIZES else {})
    if as_shot and 'WhiteBalance' in changes:
        # WBShootCond picks the WB source: 1 = the RAF's as-shot WB,
        # 2 = the WhiteBalance slot. As-shot profiles carry 1, which would
        # silently ignore a requested WB mode.
        encoded_changes.setdefault(
            'WBShootCond',
            1 if changes['WhiteBalance'] == WhiteBalance.AsShot else 2,
        )
    params = {**default_params, **as_shot, **encoded_changes}

    # Write parameters at offset 0x201
    for i in range(NUM_PARAMS):
        param_name = INDEX_TO_PARAM[i]
        value = params[param_name]

        # Convert negative values to uint32 (two's complement)
        if value < 0:
            value = (1 << 32) + value

        struct.pack_into('<I', profile, PROFILE_PARAMS_OFFSET + i*4, value)

    return bytes(profile)


def create_profile_simple(
    film_sim: int = 0x1,
    exposure: float = 0.0,
    highlights: int = 0,
    shadows: int = 0,
    color: int = 0,
    sharpness: int = 0,
    iopcode: str = DEFAULT_IOPCODE
) -> bytes:
    """
    Create profile with simple parameters

    Args:
        film_sim: Film simulation (1=Provia, 2=Velvia, etc.)
        exposure: Exposure bias in EV (-5.0 to +5.0)
        highlights: Highlight tone (-4 to +4)
        shadows: Shadow tone (-2 to +4 for X-T30, -4 to +4 for X-Processor 5)
        color: Color/saturation (-4 to +4)
        sharpness: Sharpness (-4 to +4)
        iopcode: Camera IOPCode

    Returns:
        628-byte profile
    """
    changes = {
        'FilmSimulation': film_sim,
        # Round, not truncate: 2/3 EV is 0.6667 -> 667, not 666 (the camera
        # rejects off-by-one codes for some 1/3-stop steps).
        'ExposureBias': round(exposure * 1000),
        'HighlightTone': highlights,
        'ShadowTone': shadows,
        'Color': color,
        'Sharpness': sharpness,
    }

    return create_profile_from_camera(b'', changes, iopcode)


# ==============================================================================
# Profile Parsing
# ==============================================================================

def read_raw_params(data: bytes) -> Dict[str, int]:
    """
    Read the encoded (signed) parameter values a camera profile carries.

    Every body uses the standard layout at offset 0x201; they differ only
    in how many slots they carry (X-T30: 605 bytes, header says 24 props
    but only 23 fit). Missing slots are left out. An empty or truncated
    profile yields {}.
    """
    if len(data) < 2:
        return {}
    n_props = struct.unpack_from('<H', data, 0)[0]
    available = max(0, (len(data) - PROFILE_PARAMS_OFFSET) // 4)
    params = {}
    for i in range(min(n_props, available, NUM_PARAMS)):
        params[INDEX_TO_PARAM[i]] = struct.unpack_from(
            '<i', data, PROFILE_PARAMS_OFFSET + i*4
        )[0]
    return params


def parse_profile(data: bytes) -> Dict[str, int]:
    """
    Parse d185 binary profile

    Returns user-friendly values (tone params decoded from *10 encoding)
    """
    params = read_raw_params(data)
    for param_name in TONE_PARAMS & params.keys():
        params[param_name] = decode_tone_value(params[param_name])
    if 'NoiseReduction' in params:
        params['NoiseReduction'] = decode_noise_reduction(
            params['NoiseReduction']
        )
    return params


# ==============================================================================
# Helper Functions
# ==============================================================================

def validate_params(
    film_sim: Optional[int] = None,
    exposure: Optional[float] = None,
    highlights: Optional[int] = None,
    shadows: Optional[int] = None,
    color: Optional[int] = None,
    sharpness: Optional[int] = None,
    warm_cool: Optional[int] = None,
    magenta_green: Optional[int] = None,
    file_type: Optional[int] = None,
) -> None:
    """Validate parameter ranges"""

    if file_type is not None and file_type not in _FILE_TYPE_CODES:
        raise ValueError(
            f"FileType out of range: 0x{file_type:02X} "
            "(must be one of 0x07 JPEG, 0x09 TIFF 8-bit, "
            "0x0B TIFF 16-bit, 0x12 HEIF)"
        )

    if film_sim is not None and (film_sim < 0x1 or film_sim > 0x14):
        raise ValueError(f"FilmSimulation out of range: 0x{film_sim:02X} (must be 0x01-0x14)")

    if exposure is not None and (exposure < -2.0 or exposure > 3.0):
        raise ValueError(f"Exposure out of range: {exposure} (must be -2.0 to +3.0 EV)")

    if highlights is not None and (highlights < -2 or highlights > 4):
        raise ValueError(f"Highlights out of range: {highlights} (must be -2 to +4)")

    # X-T30 shadow tone is limited to -2 to +4
    if shadows is not None and (shadows < -2 or shadows > 4):
        raise ValueError(f"Shadows out of range: {shadows} (must be -2 to +4 for X-T30)")

    if color is not None and (color < -4 or color > 4):
        raise ValueError(f"Color out of range: {color} (must be -4 to +4)")

    if sharpness is not None and (sharpness < -4 or sharpness > 4):
        raise ValueError(f"Sharpness out of range: {sharpness} (must be -4 to +4)")

    if warm_cool is not None and (warm_cool < -18 or warm_cool > 18):
        raise ValueError(f"WarmCool out of range: {warm_cool} (must be -18 to +18)")

    if magenta_green is not None and (magenta_green < -18 or magenta_green > 18):
        raise ValueError(
            f"MagentaGreen out of range: {magenta_green} (must be -18 to +18)"
        )


def dump_profile(profile: bytes) -> str:
    """Dump profile in human-readable format"""
    params = parse_profile(profile)

    lines = []
    lines.append(f"Profile size: {len(profile)} bytes, "
                 f"{len(params)} of {NUM_PARAMS} parameters")
    lines.append("=" * 60)

    for i in range(len(params)):
        param_name = INDEX_TO_PARAM[i]
        value = params[param_name]

        if param_name == 'FilmSimulation':
            lines.append(f"{i:2d}. {param_name:25s} = 0x{value:02X}")
        elif param_name == 'ExposureBias':
            ev = value / 1000.0
            lines.append(f"{i:2d}. {param_name:25s} = {value:6d} ({ev:+.2f} EV)")
        elif param_name in TONE_PARAMS:
            lines.append(f"{i:2d}. {param_name:25s} = {value:+3d}")
        else:
            lines.append(f"{i:2d}. {param_name:25s} = {value}")

    return "\n".join(lines)
