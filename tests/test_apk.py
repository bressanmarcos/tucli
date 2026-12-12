"""Tests for APK extraction with a synthetic APK."""

import zipfile

import pytest

from tucli.apk import extract_apk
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
