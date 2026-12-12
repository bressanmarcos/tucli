"""Extract app credentials from a white-label APK into a ``.env`` file.

Reads the package name and version from the binary manifest, the app
key, secret and ttid from BuildConfig fields in the dex files (or
manifest meta-data), the signing certificate hash, and decodes the
bitmap key from ``assets/t_s.bmp``.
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
    manifest_strings: list[str] = []
    if "AndroidManifest.xml" in names:
        manifest_strings = _manifest_strings(apk.read("AndroidManifest.xml"))
    dex_strings: list[str] = []
    for name in names:
        if re.fullmatch(r"classes\d*\.dex", name):
            dex_strings.extend(_dex_strings(apk.read(name)))
    all_strings = manifest_strings + dex_strings

    package = _find_package(manifest_strings) or _find_package(all_strings)
    version = _find_version(manifest_strings)

    key_candidates = _nearby_values(
        dex_strings, ("THING_SMART_APPKEY", "THING_SMART_SECRET", "BuildConfig")
    ) + _nearby_values(manifest_strings, ("THING_SMART_APPKEY",))
    app_key = _pick(key_candidates, r"[a-z0-9]{20}", ())
    if not app_key:
        app_key = _pick(all_strings, r"[a-z0-9]{20}", ())
    secret_candidates = _nearby_values(
        dex_strings, ("THING_SMART_SECRET", "THING_SMART_APPKEY", "BuildConfig")
    )
    app_secret = _pick(secret_candidates, r"[a-z0-9]{32}", (app_key,))
    ttid_candidates = _nearby_values(dex_strings, ("THING_SMART_TTID", "ttid"))
    ttid = ""
    for candidate in ttid_candidates:
        if "@" in candidate and len(candidate) < 80:
            ttid = candidate
            break
    if not ttid and app_key:
        ttid = f"sdk_international@{app_key}"

    bmp_key = ""
    bmp_name = next(
        (n for n in names if n.endswith("assets/t_s.bmp") or n == "assets/t_s.bmp"),
        None,
    )
    if bmp_name and app_key:
        try:
            bmp_key = decode_bmp_key(app_key, apk.read(bmp_name))
        except DecodeError as exc:
            raise TucliError(f"could not decode assets/t_s.bmp: {exc}") from exc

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


_STRING_RE = re.compile(rb"[\x20-\x7e]{4,}")


def _manifest_strings(data: bytes) -> list[str]:
    """Extract strings from a binary AndroidManifest (UTF-16 pool)."""
    strings: list[str] = []
    for match in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", data):
        strings.append(match.group().decode("utf-16-le", "ignore"))
    strings.extend(_dex_strings(data))
    return strings


def _dex_strings(data: bytes) -> list[str]:
    return [m.group().decode("ascii", "ignore") for m in _STRING_RE.finditer(data)]


def _find_package(strings: list[str]) -> str:
    for text in strings:
        if re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", text) and (
            "tuya" in text or "smart" in text or text.count(".") >= 2
        ):
            return text
    return ""


def _find_version(strings: list[str]) -> str:
    for text in strings:
        if re.fullmatch(r"\d+\.\d+\.\d+", text):
            return text
    return ""


def _nearby_values(strings: list[str], markers: tuple[str, ...]) -> list[str]:
    """Collect candidate values that appear near marker strings."""
    found: list[str] = []
    for index, text in enumerate(strings):
        if any(marker in text for marker in markers):
            for candidate in strings[max(0, index - 6) : index + 7]:
                if candidate not in found:
                    found.append(candidate)
    return found


def _pick(candidates: list[str], pattern: str, exclude: tuple[str, ...]) -> str:
    for candidate in candidates:
        if candidate in exclude:
            continue
        if re.fullmatch(pattern, candidate):
            return candidate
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
    return ""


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
    # Fallback: scan for a DER certificate sequence.
    index = blob.find(b"\x30\x82")
    while index != -1 and index + 4 <= len(blob):
        length = struct.unpack(">H", blob[index + 2 : index + 4])[0] + 4
        if 200 < length <= len(blob) - index:
            return blob[index : index + length]
        index = blob.find(b"\x30\x82", index + 1)
    return b""
