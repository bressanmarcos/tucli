"""Decode the bitmap key from ``assets/t_s.bmp``.

The image pixels hold a Vandermonde system over the rationals, keyed
by the app key, whose solution is the bitmap key.

Adapted from eisbaw/babymonitor-client (MIT, Copyright (c) 2026
Mark Ruvald Pedersen).
"""

from __future__ import annotations

from fractions import Fraction

_HEADER_SIZE = 0x36
_MIN_FILE_SIZE = 0x2800
_MAX_FILE_SIZE = 0x200001


class DecodeError(Exception):
    """The bitmap does not decode for the given app key."""


def decode_bmp_key(app_key: str, bmp_raw: bytes) -> str:
    """Decode the bitmap key for an app key.

    Args:
        app_key: App key compiled into the APK.
        bmp_raw: Content of ``assets/t_s.bmp``.

    Returns:
        The bitmap key as hex text.

    Raises:
        DecodeError: When the image does not decode for this app key.
    """
    keys = _decode_keys(app_key.encode(), bmp_raw)
    if not keys:
        raise DecodeError("no bitmap key decoded")
    return keys[0]


def _decode_keys(app_key: bytes, bmp_raw: bytes) -> list[str]:
    """Decode every key stored in the bitmap.

    Args:
        app_key: App key bytes, used to locate the payload.
        bmp_raw: Content of ``assets/t_s.bmp``.

    Returns:
        The decoded keys as hex text.

    Raises:
        DecodeError: When the header or the selector byte is invalid.
    """
    pixels = _pixel_data(bmp_raw)
    base = _base_offset(app_key, len(pixels))
    mode = pixels[base]
    if mode not in (1, 2):
        raise DecodeError(f"invalid selector byte: {mode}")
    return _decode(pixels, app_key, mode)


def _decode(pixels: bytes, app_key: bytes, mode: int) -> list[str]:
    """Read the value pairs for one mode and solve them into keys.

    Args:
        pixels: Pixel data of the bitmap.
        app_key: App key bytes, used to locate the payload.
        mode: Selector byte read from the payload, 1 or 2.

    Returns:
        The decoded keys as hex text.

    Raises:
        DecodeError: When counts are invalid or a system has no
            integral solution.
    """
    length = len(pixels)
    if length == 0:
        raise DecodeError("empty pixel data")
    seed = _hash(app_key) % length // 2
    base = seed % length
    if pixels[base] != mode:
        raise DecodeError(f"selector {pixels[base]} does not match mode {mode}")

    key_count = pixels[(base + 1) % length]
    if not 0 < key_count < 6:
        raise DecodeError(f"invalid key count: {key_count}")
    pair_count = pixels[(base + 2) % length]
    if pair_count == 0:
        raise DecodeError("invalid pair count: 0")

    # The offset walk starts three positions past the base, after the
    # selector, key count and pair count bytes.
    offset = (_offset_step(pixels, (base + 3) % length) ^ seed) % length
    pairs: list[tuple[str, str]] = []
    for _ in range(pair_count):
        pair_start = offset
        if mode == 1:
            first, offset = _read_raw_pair(pixels, offset)
        else:
            first, offset = _read_packed_pair(pixels, offset)
        pairs.append(first)
        if mode == 1:
            # Each step xors against the offset where the pair began.
            offset = (_offset_step(pixels, offset) ^ pair_start) % length

    group_size = pair_count // key_count or pair_count
    keys: list[str] = []
    for index in range(key_count):
        chunk = pairs[index * group_size : (index + 1) * group_size]
        if not chunk:
            continue
        solved = _solve(chunk)
        if solved is None:
            raise DecodeError("key system has no integral solution")
        keys.append(solved.hex())
    return keys


def _pixel_data(raw: bytes) -> bytes:
    """Validate the BMP header and return the pixel data.

    Args:
        raw: Content of ``assets/t_s.bmp``.

    Returns:
        The pixel bytes the payload offsets index into.

    Raises:
        DecodeError: When the header is not a supported bitmap.
    """
    if raw[0:2] != b"BM":
        raise DecodeError("missing BM magic")
    file_size = int.from_bytes(raw[2:6], "little")
    if not _MIN_FILE_SIZE <= file_size < _MAX_FILE_SIZE:
        raise DecodeError(f"invalid file size: {file_size}")
    data_offset = int.from_bytes(raw[10:14], "little")
    if file_size - _HEADER_SIZE < data_offset:
        raise DecodeError("pixel data offset past end of file")
    bits_per_pixel = int.from_bytes(raw[0x1C:0x1E], "little")
    if bits_per_pixel not in (24, 32):
        raise DecodeError(f"invalid bits per pixel: {bits_per_pixel}")
    if int.from_bytes(raw[0x1E:0x22], "little") != 0:
        raise DecodeError("compressed bitmaps are not supported")
    pixel_length = file_size - data_offset
    return raw[_HEADER_SIZE : _HEADER_SIZE + pixel_length]


def _base_offset(app_key: bytes, length: int) -> int:
    """Return the payload base offset for an app key.

    Args:
        app_key: App key bytes.
        length: Length of the pixel data.

    Returns:
        Offset of the selector byte within the pixel data.
    """
    return _hash(app_key) % length // 2 % length


def _hash(data: bytes) -> int:
    """Hash bytes the way the payload locator expects.

    Args:
        data: Bytes to hash, up to the first NUL byte.

    Returns:
        Absolute value of the signed 32-bit hash.
    """
    value = 0
    for byte in data.split(b"\x00", 1)[0]:
        value = (value * 31 + byte) & 0xFFFFFFFF
    if value >= 0x80000000:
        value -= 0x100000000
    return abs(value)


def _offset_step(pixels: bytes, offset: int) -> int:
    """Read four pixel bytes at an offset as a big-endian integer.

    Args:
        pixels: Pixel data of the bitmap.
        offset: Start offset, wrapped around the pixel data.

    Returns:
        The four bytes packed into one integer.
    """
    length = len(pixels)
    result = 0
    for index in range(4):
        result = (result << 8) | pixels[(offset + index) % length]
    return result


def _read_raw_pair(pixels: bytes, offset: int) -> tuple[tuple[str, str], int]:
    """Read one pair of length-prefixed raw values (mode 1).

    Args:
        pixels: Pixel data of the bitmap.
        offset: Offset of the first length byte.

    Returns:
        The pair as hex text, and the offset after it.
    """
    length = len(pixels)
    first_length = pixels[offset % length]
    first = _read_raw_value(pixels, offset + 1, first_length)
    second_offset = offset + 1 + first_length
    second_length = pixels[second_offset % length]
    second = _read_raw_value(pixels, second_offset + 1, second_length)
    return (first, second), (second_offset + 1 + second_length) % length


def _read_raw_value(pixels: bytes, offset: int, length: int) -> str:
    """Read raw pixel bytes as hex text.

    Args:
        pixels: Pixel data of the bitmap.
        offset: Start offset, wrapped around the pixel data.
        length: Number of bytes to read.

    Returns:
        The bytes as hex text.
    """
    total = len(pixels)
    values = [pixels[(offset + index) % total] for index in range(length)]
    return _to_hex(values)


def _read_packed_pair(pixels: bytes, offset: int) -> tuple[tuple[str, str], int]:
    """Read one pair of length-prefixed packed values (mode 2).

    Args:
        pixels: Pixel data of the bitmap.
        offset: Offset of the first length byte.

    Returns:
        The pair as hex text, and the offset after it.
    """
    first_length, offset = _read_packed_byte(pixels, offset)
    first, offset = _read_packed_value(pixels, offset, first_length)
    second_length, offset = _read_packed_byte(pixels, offset)
    second, offset = _read_packed_value(pixels, offset, second_length)
    return (first, second), offset


def _read_packed_value(pixels: bytes, offset: int, length: int) -> tuple[str, int]:
    """Read packed bytes as hex text.

    Args:
        pixels: Pixel data of the bitmap.
        offset: Start offset in the pixel data.
        length: Number of packed bytes to read.

    Returns:
        The bytes as hex text, and the offset after them.
    """
    values: list[int] = []
    for _ in range(length):
        value, offset = _read_packed_byte(pixels, offset)
        values.append(value)
    return _to_hex(values), offset


def _read_packed_byte(pixels: bytes, offset: int) -> tuple[int, int]:
    """Rebuild one byte from the low bits of eight pixel bytes.

    Args:
        pixels: Pixel data of the bitmap.
        offset: Start offset in the pixel data.

    Returns:
        The rebuilt byte, and the offset after it.
    """
    length = len(pixels)
    value = 0
    for bit in range(8):
        if offset >= length:
            offset %= length
        value |= (pixels[offset] & 1) << bit
        offset += 1
    return value, offset


def _solve(pairs: list[tuple[str, str]]) -> bytes | None:
    """Solve the Vandermonde system built from value pairs.

    Args:
        pairs: Pairs of hex values, as points and results.

    Returns:
        The solved key bytes, or None when the system is singular
        or the solution is not a non-negative integer.
    """
    size = len(pairs)
    if size == 0:
        return None
    points = [_fraction(first) for first, _ in pairs]
    results = [_fraction(second) for _, second in pairs]
    matrix: list[list[Fraction]] = []
    for row in range(size):
        entries = [points[row] ** (size - 1 - column) for column in range(size)]
        entries.append(results[row])
        matrix.append(entries)

    for column in range(size):
        pivot = next(
            (row for row in range(column, size) if matrix[row][column] != 0),
            None,
        )
        if pivot is None:
            return None
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        for row in range(column + 1, size):
            if matrix[row][column] == 0:
                continue
            factor = matrix[row][column] / matrix[column][column]
            for index in range(column, size + 1):
                matrix[row][index] -= factor * matrix[column][index]

    divisor = matrix[size - 1][size - 1]
    if divisor == 0:
        return None
    solution = matrix[size - 1][size] / divisor
    if solution.denominator != 1 or solution.numerator < 0:
        return None
    if solution.numerator == 0:
        return b""
    length = (solution.numerator.bit_length() + 7) // 8
    return solution.numerator.to_bytes(length, "big").lstrip(b"\x00")


def _to_hex(values: list[int]) -> str:
    """Format byte values as hex text.

    Args:
        values: Byte values to format.

    Returns:
        Two hex digits per value, concatenated.
    """
    return "".join(f"{value & 0xFF:02x}" for value in values)


def _fraction(text: str) -> Fraction:
    """Parse a hex integer or fraction.

    Args:
        text: Hex value, optionally as ``numerator/denominator``.

    Returns:
        The exact rational value.
    """
    if not text:
        return Fraction(0)
    if "/" in text:
        numerator, denominator = text.split("/", 1)
        return Fraction(int(numerator, 16), int(denominator, 16))
    return Fraction(int(text, 16))
