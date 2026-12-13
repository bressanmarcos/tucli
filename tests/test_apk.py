"""Tests for APK extraction with synthetic APK pieces."""

import struct
import zipfile

import pytest

from tucli.apk import (
    _dex_string_pool,
    _find_secret,
    _manifest_attrs,
    _manifest_meta_data,
    _signing_block_cert,
    extract_apk,
)
from tucli.bmp import DecodeError, decode_bmp_key
from tucli.errors import TucliError


def test_extract_missing_file(tmp_path):
    with pytest.raises(TucliError):
        extract_apk(tmp_path / "nope.apk")


def test_extract_not_zip(tmp_path):
    path = tmp_path / "app.apk"
    path.write_bytes(b"not a zip")
    with pytest.raises(TucliError):
        extract_apk(path)


def test_extract_incomplete_apk_reports_missing(tmp_path):
    path = tmp_path / "app.apk"
    with zipfile.ZipFile(path, "w") as apk:
        apk.writestr("AndroidManifest.xml", "com.example.smartlife 1.2.3")
        apk.writestr(
            "classes.dex",
            "THING_SMART_APPKEY abcdefghijklmnopqrst "
            "THING_SMART_SECRET abcdefghijklmnopqrstuvwxyz012345",
        )
    with pytest.raises(TucliError) as exc:
        extract_apk(path)
    assert "TUCLI_BMP_KEY" in str(exc.value)


def test_bmp_decode_rejects_garbage():
    with pytest.raises(DecodeError):
        decode_bmp_key("YOUR_APP_KEY", b"not a bmp")


def test_dex_string_pool_and_secret_after_app_key():
    key = "a" * 20
    secret = "b" * 32
    dex = _synthetic_dex([key, secret])
    pool = _dex_string_pool(dex)
    assert pool == [key, secret]
    assert _find_secret([(dex, pool)], key) == secret


def test_manifest_attrs_and_meta_data():
    manifest = _synthetic_manifest()
    assert _manifest_attrs(manifest) == {
        "package": "com.example.smart",
        "versionName": "1.2.3",
    }
    assert _manifest_meta_data(manifest) == {
        "THING_SMART_APPKEY": "a" * 20,
        "THING_SMART_SECRET": "b" * 32,
    }


def test_signing_block_cert(tmp_path):
    cert = b"\x30\x82\x01\x00" + b"x" * 252
    path = tmp_path / "signed.apk"
    with zipfile.ZipFile(path, "w") as apk:
        apk.writestr("classes.dex", b"dex\n")
    _insert_signing_block(path, cert)
    with zipfile.ZipFile(path) as apk:
        assert _signing_block_cert(apk) == cert


def _synthetic_dex(strings):
    header = bytearray(0x70)
    header[0:4] = b"dex\n"
    pool_offset = 0x70
    data_offset = pool_offset + 4 * len(strings)
    offsets = []
    blob = bytearray()
    for text in strings:
        offsets.append(data_offset + len(blob))
        encoded = text.encode()
        blob.append(len(encoded))
        blob.extend(encoded)
        blob.append(0)
    struct.pack_into("<II", header, 0x38, len(strings), pool_offset)
    dex = bytes(header) + b"".join(struct.pack("<I", o) for o in offsets) + bytes(blob)
    for index in range(len(strings)):
        dex += bytes([0x1A, index]) + struct.pack("<H", index)
    return dex


def _synthetic_manifest():
    strings = [
        "manifest",
        "package",
        "com.example.smart",
        "versionName",
        "1.2.3",
        "meta-data",
        "name",
        "value",
        "THING_SMART_APPKEY",
        "a" * 20,
        "THING_SMART_SECRET",
        "b" * 32,
    ]
    pool = _axml_string_pool(strings)
    elements = _axml_element(
        strings,
        "manifest",
        [("package", "com.example.smart"), ("versionName", "1.2.3")],
    )
    elements += _axml_element(
        strings, "meta-data", [("name", "THING_SMART_APPKEY"), ("value", "a" * 20)]
    )
    elements += _axml_element(
        strings, "meta-data", [("name", "THING_SMART_SECRET"), ("value", "b" * 32)]
    )
    body = pool + elements
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + body


def _axml_string_pool(strings):
    header_size = 28
    offsets = []
    blob = bytearray()
    for text in strings:
        offsets.append(len(blob))
        blob.extend(struct.pack("<H", len(text)))
        blob.extend(text.encode("utf-16-le"))
        blob.extend(b"\x00\x00")
    size = header_size + 4 * len(strings) + len(blob)
    header = struct.pack(
        "<HHIIIIII",
        0x0001,
        header_size,
        size,
        len(strings),
        0,
        0,
        header_size + 4 * len(strings),
        0,
    )
    return header + b"".join(struct.pack("<I", o) for o in offsets) + bytes(blob)


def _axml_element(strings, element, attrs):
    attr_start = 20
    attr_size = 20
    size = 16 + attr_start + attr_size * len(attrs)
    chunk = struct.pack("<HHI", 0x0102, 16, size)
    chunk += struct.pack("<III", 0, 0xFFFFFFFF, 0xFFFFFFFF)
    chunk += struct.pack("<I", strings.index(element))
    chunk += struct.pack("<HHH", attr_start, attr_size, len(attrs))
    chunk += struct.pack("<HHH", 0, 0, 0)
    for name, value in attrs:
        chunk += struct.pack(
            "<III", 0xFFFFFFFF, strings.index(name), strings.index(value)
        )
        chunk += struct.pack("<HBBI", 8, 0, 0x03, strings.index(value))
    return chunk


def _insert_signing_block(path, cert):
    data = path.read_bytes()
    eocd = data.rfind(b"PK\x05\x06")
    central_offset = struct.unpack_from("<I", data, eocd + 16)[0]
    signed_data = struct.pack("<I", 0)
    signed_data += struct.pack("<I", 4 + len(cert)) + struct.pack("<I", len(cert))
    signed_data += cert
    signer = struct.pack("<I", len(signed_data) + 4)
    signer += struct.pack("<I", len(signed_data)) + signed_data
    pair_value = struct.pack("<I", len(signer)) + signer
    pair = struct.pack("<QI", 4 + len(pair_value), 0x7109871A) + pair_value
    block_size = len(pair) + 24
    block = struct.pack("<Q", block_size) + pair
    block += struct.pack("<Q", block_size) + b"APK Sig Block 42"
    new_data = data[:central_offset] + block + data[central_offset:]
    new_eocd = new_data.rfind(b"PK\x05\x06")
    new_data = (
        new_data[: new_eocd + 16]
        + struct.pack("<I", central_offset + len(block))
        + new_data[new_eocd + 20 :]
    )
    path.write_bytes(new_data)
