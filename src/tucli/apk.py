"""Extract app credentials from a white-label APK into a ``.env`` file.

Reads the package name and version from the binary manifest, finds the
app key in the dex string pools (the right candidate is the one that
decodes ``assets/t_s.bmp``), reads the app secret from the
``const-string`` that follows it in bytecode, and hashes the signing
certificate.
"""

from __future__ import annotations

import hashlib
import re
import struct
import zipfile
from typing import TYPE_CHECKING, Any

from tucli.bmp import DecodeError, decode_bmp_key
from tucli.errors import TucliError

if TYPE_CHECKING:
    from pathlib import Path


def extract_apk(path: Path) -> dict[str, str]:
    """Extract credential values from an APK.

    Args:
        path: APK file.

    Returns:
        ``TUCLI_*`` values ready for a ``.env`` file.

    Raises:
        TucliError: When the file is not an APK or key fields are missing.
    """
    if not path.is_file():
        raise TucliError(f"APK not found: {path}")
    try:
        apk = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise TucliError(f"not an APK (zip) file: {path}") from exc
    names = apk.namelist()

    manifest_attrs: dict[str, str] = {}
    manifest_meta: dict[str, str] = {}
    manifest_strings: list[str] = []
    if "AndroidManifest.xml" in names:
        manifest_data = apk.read("AndroidManifest.xml")
        manifest_attrs = _manifest_attrs(manifest_data)
        manifest_meta = _manifest_meta_data(manifest_data)
        manifest_strings = _printable_strings(manifest_data)
    dex_files = [
        (data, _dex_string_pool(data))
        for name in names
        if re.fullmatch(r"classes\d*\.dex", name)
        for data in (apk.read(name),)
    ]
    dex_strings = [text for _, pool in dex_files for text in pool]

    package = manifest_attrs.get("package") or _find_package(
        manifest_strings + dex_strings
    )
    version = manifest_attrs.get("versionName") or _find_version(manifest_strings)

    bmp_files = [
        apk.read(name)
        for name in names
        if name.startswith("assets/") and name.endswith(".bmp")
    ]
    app_key, bmp_key = _find_app_key(
        dex_strings, bmp_files, manifest_meta.get("THING_SMART_APPKEY", "")
    )
    app_secret = manifest_meta.get("THING_SMART_SECRET") or _find_secret(
        dex_files, app_key
    )
    ttid = f"sdk_international@{app_key}" if app_key else ""

    values: dict[str, Any] = {
        "TUCLI_APP_PACKAGE": package,
        "TUCLI_APP_VERSION": version,
        "TUCLI_TTID": ttid,
        "TUCLI_CHANNEL": "oem",
        "TUCLI_APP_KEY": app_key,
        "TUCLI_APP_SECRET": app_secret,
        "TUCLI_CERT_SHA256": _cert_sha256(apk),
        "TUCLI_BMP_KEY": bmp_key,
    }
    missing = [
        key
        for key in (
            "TUCLI_APP_PACKAGE",
            "TUCLI_APP_KEY",
            "TUCLI_APP_SECRET",
            "TUCLI_CERT_SHA256",
            "TUCLI_BMP_KEY",
        )
        if not values[key]
    ]
    if missing:
        raise TucliError(
            "could not extract from APK: "
            + ", ".join(missing)
            + ". Fill them in manually in the .env file."
        )
    return {key: str(value) for key, value in values.items() if value}


def _manifest_attrs(data: bytes) -> dict[str, str]:
    """Read the ``<manifest>`` attributes from a binary AndroidManifest.

    Args:
        data: Raw ``AndroidManifest.xml`` content.

    Returns:
        Attribute name to string value, empty when parsing fails.
    """
    if len(data) < 8 or struct.unpack_from("<H", data, 0)[0] != 0x0003:
        return {}
    strings: list[str] = []
    attrs: dict[str, str] = {}
    offset = 8
    while offset + 8 <= len(data):
        chunk_type, header_size, size = struct.unpack_from("<HHI", data, offset)
        if size <= 0 or offset + size > len(data):
            break
        if chunk_type == 0x0001:
            strings = _axml_string_pool(data, offset, header_size)
        elif chunk_type == 0x0102 and strings:
            name_index = struct.unpack_from("<I", data, offset + 20)[0]
            if name_index < len(strings) and strings[name_index] == "manifest":
                attrs = _axml_attributes(data, offset, strings)
        offset += size
    return attrs


def _manifest_meta_data(data: bytes) -> dict[str, str]:
    """Read ``<meta-data>`` name and value pairs from a binary manifest.

    Args:
        data: Raw ``AndroidManifest.xml`` content.

    Returns:
        Meta-data name to string value.
    """
    if len(data) < 8 or struct.unpack_from("<H", data, 0)[0] != 0x0003:
        return {}
    strings: list[str] = []
    meta: dict[str, str] = {}
    offset = 8
    while offset + 8 <= len(data):
        chunk_type, header_size, size = struct.unpack_from("<HHI", data, offset)
        if size <= 0 or offset + size > len(data):
            break
        if chunk_type == 0x0001:
            strings = _axml_string_pool(data, offset, header_size)
        elif chunk_type == 0x0102 and strings:
            name_index = struct.unpack_from("<I", data, offset + 20)[0]
            if name_index < len(strings) and strings[name_index] == "meta-data":
                attrs = _axml_attributes(data, offset, strings)
                if attrs.get("name") and attrs.get("value"):
                    meta[attrs["name"]] = attrs["value"]
        offset += size
    return meta


def _axml_string_pool(data: bytes, offset: int, header_size: int) -> list[str]:
    """Decode a binary XML string pool chunk."""
    count, _, flags, strings_start = struct.unpack_from("<IIII", data, offset + 8)
    utf8 = bool(flags & 0x100)
    strings = []
    for index in range(count):
        entry = struct.unpack_from("<I", data, offset + header_size + 4 * index)[0]
        pos = offset + strings_start + entry
        if utf8:
            for _ in range(2):
                if data[pos] & 0x80:
                    pos += 1
                pos += 1
            end = data.index(b"\x00", pos)
            strings.append(data[pos:end].decode("utf-8", "replace"))
        else:
            length = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            if length & 0x8000:
                length = ((length & 0x7FFF) << 16) | struct.unpack_from(
                    "<H", data, pos
                )[0]
                pos += 2
            strings.append(data[pos : pos + 2 * length].decode("utf-16-le", "replace"))
    return strings


def _axml_attributes(data: bytes, offset: int, strings: list[str]) -> dict[str, str]:
    """Decode the attributes of a binary XML start element chunk."""
    attr_start, attr_size, attr_count = struct.unpack_from("<HHH", data, offset + 24)
    attrs: dict[str, str] = {}
    for index in range(attr_count):
        pos = offset + 16 + attr_start + index * attr_size
        _, name_index, raw_index = struct.unpack_from("<III", data, pos)
        if name_index >= len(strings):
            continue
        value_index = raw_index
        if value_index == 0xFFFFFFFF and data[pos + 15] == 0x03:
            value_index = struct.unpack_from("<I", data, pos + 16)[0]
        if value_index < len(strings):
            attrs[strings[name_index]] = strings[value_index]
    return attrs


def _dex_string_pool(data: bytes) -> list[str]:
    """Return the exact strings of a dex file, in pool order.

    Falls back to printable runs when the header does not parse.
    """
    if len(data) < 0x70 or not data.startswith(b"dex\n"):
        return _printable_strings(data)
    count, pool_offset = struct.unpack_from("<II", data, 0x38)
    strings = []
    try:
        for index in range(count):
            entry = struct.unpack_from("<I", data, pool_offset + 4 * index)[0]
            length, pos = _uleb128(data, entry)
            strings.append(data[pos : pos + length].decode("utf-8", "replace"))
    except (struct.error, IndexError):
        return _printable_strings(data)
    return strings


def _uleb128(data: bytes, offset: int) -> tuple[int, int]:
    """Decode an unsigned LEB128 value and return it with the next offset."""
    result = 0
    shift = 0
    while True:
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, offset
        shift += 7


def _printable_strings(data: bytes) -> list[str]:
    """Extract printable ASCII and UTF-16LE runs from raw bytes."""
    strings = [
        match.group().decode("utf-16-le", "ignore")
        for match in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", data)
    ]
    strings.extend(
        match.group().decode("ascii", "ignore")
        for match in re.finditer(rb"[\x20-\x7e]{4,}", data)
    )
    return strings


def _find_package(strings: list[str]) -> str:
    """Guess the package name from loose strings, as a fallback."""
    for text in strings:
        if re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", text) and (
            "tuya" in text or "smart" in text or text.count(".") >= 2
        ):
            return text
    return ""


def _find_version(strings: list[str]) -> str:
    """Guess the version name from loose strings, as a fallback."""
    for text in strings:
        if re.fullmatch(r"\d+\.\d+\.\d+", text):
            return text
    return ""


def _find_app_key(
    dex_strings: list[str], bmp_files: list[bytes], preferred: str = ""
) -> tuple[str, str]:
    """Pick the app key candidate that decodes a bitmap key.

    Args:
        dex_strings: All dex pool strings.
        bmp_files: Contents of the ``assets/t_s*.bmp`` files.
        preferred: App key from manifest meta-data, tried first.

    Returns:
        The app key and the decoded bitmap key, either possibly empty.
    """
    candidates = list(
        dict.fromkeys(
            text for text in dex_strings if re.fullmatch(r"[a-z0-9]{20}", text)
        )
    )
    if preferred and preferred not in candidates:
        candidates.insert(0, preferred)
    elif preferred:
        candidates.remove(preferred)
        candidates.insert(0, preferred)
    for candidate in candidates:
        for bmp_data in bmp_files:
            try:
                return candidate, decode_bmp_key(candidate, bmp_data)
            except DecodeError:
                continue
    return (preferred or (candidates[0] if candidates else "")), ""


def _find_secret(dex_files: list[tuple[bytes, list[str]]], app_key: str) -> str:
    """Read the app secret loaded right after the app key in bytecode.

    The app assigns key and secret from adjacent ``const-string``
    instructions, so the first 32 character string loaded after the
    app key reference is the secret.
    """
    if not app_key:
        return ""
    for data, pool in dex_files:
        if app_key not in pool:
            continue
        key_index = pool.index(app_key)
        for offset in _const_string_refs(data, key_index):
            secret = _next_const_string(data, pool, offset)
            if secret:
                return secret
    return ""


def _const_string_refs(data: bytes, string_index: int) -> list[int]:
    """Return offsets of ``const-string`` loads of one pool string."""
    refs = []
    for offset in range(len(data) - 4):
        opcode = data[offset]
        if (
            opcode == 0x1A
            and struct.unpack_from("<H", data, offset + 2)[0] == string_index
        ) or (
            opcode == 0x1B
            and offset + 6 <= len(data)
            and struct.unpack_from("<I", data, offset + 2)[0] == string_index
        ):
            refs.append(offset)
    return refs


def _next_const_string(data: bytes, pool: list[str], offset: int) -> str:
    """Return the first 32 character string loaded after an offset."""
    for pos in range(offset + 4, min(len(data) - 3, offset + 64)):
        if data[pos] != 0x1A:
            continue
        index = struct.unpack_from("<H", data, pos + 2)[0]
        if index < len(pool) and re.fullmatch(r"[A-Za-z0-9]{32}", pool[index]):
            return pool[index]
    return ""


def _cert_sha256(apk: zipfile.ZipFile) -> str:
    """Return the SHA-256 of the APK signing certificate, hex."""
    for name in apk.namelist():
        upper = name.upper()
        if upper.startswith("META-INF/") and upper.endswith((".RSA", ".DSA", ".EC")):
            blob = apk.read(name)
            cert = _pkcs7_first_cert(blob)
            if cert:
                return hashlib.sha256(cert).hexdigest()
    cert = _signing_block_cert(apk)
    return hashlib.sha256(cert).hexdigest() if cert else ""


def _signing_block_cert(apk: zipfile.ZipFile) -> bytes:
    """Return the first signer certificate from the APK Signing Block.

    Covers APKs signed only with scheme v2 or v3, which carry no
    ``META-INF/*.RSA`` entry.
    """
    try:
        handle = apk.fp
        if handle is None:
            return b""
        handle.seek(0, 2)
        total = handle.tell()
        tail_size = min(total, 66000)
        handle.seek(total - tail_size)
        tail = handle.read(tail_size)
        eocd = tail.rfind(b"PK\x05\x06")
        if eocd < 0:
            return b""
        central_offset = struct.unpack_from("<I", tail, eocd + 16)[0]
        handle.seek(central_offset - 24)
        footer = handle.read(24)
        block_size = struct.unpack_from("<Q", footer, 0)[0]
        if footer[8:24] != b"APK Sig Block 42":
            return b""
        start = central_offset - (block_size + 8)
        handle.seek(start + 8)
        block = handle.read(block_size - 24)
    except (OSError, struct.error):
        return b""
    offset = 0
    while offset + 12 <= len(block):
        pair_length = struct.unpack_from("<Q", block, offset)[0]
        pair_id = struct.unpack_from("<I", block, offset + 8)[0]
        if pair_id == 0x7109871A:
            return _v2_signer_cert(block[offset + 12 : offset + 8 + pair_length])
        offset += 8 + pair_length
    return b""


def _v2_signer_cert(block: bytes) -> bytes:
    """Return the first certificate of the first v2 signer.

    The signer is length-prefixed twice over (signer, then signed
    data) before the digests sequence, and some signers carry one
    more length word, so both digest offsets are tried and the
    certificate is accepted only when it parses as DER.
    """
    for digests_at in (12, 8):
        cert = _cert_after_digests(block, digests_at)
        if cert:
            return cert
    return b""


def _cert_after_digests(block: bytes, digests_at: int) -> bytes:
    """Return the first certificate after the digests at an offset."""
    try:
        digests_length = struct.unpack_from("<I", block, digests_at)[0]
        pos = digests_at + 4 + digests_length
        certs_length = struct.unpack_from("<I", block, pos)[0]
        cert_length = struct.unpack_from("<I", block, pos + 4)[0]
        cert = block[pos + 8 : pos + 8 + cert_length]
    except struct.error:
        return b""
    if len(cert) != cert_length or certs_length < 4 + cert_length:
        return b""
    return cert if cert[:2] == b"\x30\x82" else b""


def _pkcs7_first_cert(blob: bytes) -> bytes:
    """Extract the first certificate DER from a PKCS#7 signature block."""
    try:
        from cryptography.hazmat.primitives.serialization import Encoding
        from cryptography.hazmat.primitives.serialization.pkcs7 import (
            load_der_pkcs7_certificates,
        )

        certs = load_der_pkcs7_certificates(blob)
        if certs:
            return certs[0].public_bytes(Encoding.DER)
    except Exception:
        pass
    index = blob.find(b"\x30\x82")
    while index != -1 and index + 4 <= len(blob):
        length = struct.unpack(">H", blob[index + 2 : index + 4])[0] + 4
        if 200 < length <= len(blob) - index:
            return blob[index : index + length]
        index = blob.find(b"\x30\x82", index + 1)
    return b""
