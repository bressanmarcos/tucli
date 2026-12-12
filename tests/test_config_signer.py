"""Tests for profile config and signing."""

import json
import stat

from tucli.config import Profile, Session, State, load_profile, parse_env_text
from tucli.signer import ThingSigner, aes_gcm_decrypt, aes_gcm_encrypt, canonical_string


def test_parse_env_text():
    values = parse_env_text('# comment\nA=1\nB="two"\n\nC=\n')
    assert values == {"A": "1", "B": "two", "C": ""}


def test_load_profile_precedence(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tucli").mkdir()
    (tmp_path / "tucli" / "smartlife.env").write_text(
        "TUCLI_APP_KEY=filekey\nTUCLI_APP_PACKAGE=com.example.app\n"
    )
    monkeypatch.setenv("TUCLI_APP_KEY", "envkey")
    profile = load_profile("smartlife")
    assert profile.app_key == "envkey"
    assert profile.package == "com.example.app"
    assert profile.ttid == "sdk_international@envkey"


def test_profile_missing():
    profile = make_profile(app_key="")
    assert profile.missing() == ["TUCLI_APP_KEY"]


def test_session_roundtrip_mode(tmp_path):
    path = tmp_path / "session.json"
    Session(sid="s", ecode="e").save(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    loaded = Session.load(path)
    assert loaded is not None and loaded.sid == "s"
    assert Session.load(tmp_path / "nope.json") is None


def test_state_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    State(device_id="YOUR_DEV_ID", device_name="Lamp").save(path)
    assert State.load(path).device_id == "YOUR_DEV_ID"
    assert State.load(tmp_path / "nope.json").device_id is None


def test_signer_bmp_hex_is_raw_bytes():
    signer = ThingSigner(make_profile())
    material = signer.master_material()
    assert bytes.fromhex("11" * 32) in material
    assert b"1111" not in material.split(b"_")[2]


def test_signer_bmp_text_is_ascii():
    signer = ThingSigner(make_profile(bmp_key="somebmpkeyvalue"))
    assert b"somebmpkeyvalue" in signer.master_material()


def test_canonical_string_filters_and_swaps():
    canonical = canonical_string(
        {"a": "thing.m.device.get", "v": "1.0", "postData": "abc", "junk": "x"}
    )
    parts = canonical.split("||")
    assert parts[0] == "a=thing.m.device.get"
    assert not any(part.startswith("junk") for part in parts)
    assert any(part.startswith("postData=") and "abc" not in part for part in parts)


def test_sign_and_aes_roundtrip():
    signer = ThingSigner(make_profile())
    assert len(signer.sign("a=x")) == 64
    assert len(signer.channel_key()) == 8
    key = signer.derive_aes_key("req-1", "ecode")
    blob = aes_gcm_encrypt(key, b'{"hello": 1}')
    assert aes_gcm_decrypt(key, blob) == b'{"hello": 1}'
    assert json.loads(aes_gcm_decrypt(key, blob)) == {"hello": 1}


def make_profile(**kwargs):
    values = {
        "name": "smartlife",
        "package": "com.example.app",
        "app_key": "YOUR_APP_KEY",
        "app_secret": "YOUR_APP_SECRET",
        "cert_sha256": "aa" * 32,
        "bmp_key": "11" * 32,
    }
    values.update(kwargs)
    return Profile(**values)
