"""Synchronous client for the Tuya mobile API (ThingClips)."""

from __future__ import annotations

import base64
import contextlib
import gzip
import hashlib
import json
import re
import time
import uuid
from typing import TYPE_CHECKING, Any

import httpx

from tucli.config import Profile, Session
from tucli.errors import ApiError, AuthError
from tucli.signer import ThingSigner, aes_gcm_decrypt, aes_gcm_encrypt, canonical_string

if TYPE_CHECKING:
    from types import TracebackType


class TuyaClient:
    """Client bound to one app profile.

    Args:
        profile: App credentials and identity.
        transport: Optional httpx transport, for tests.
        timezone: Time zone reported to the API.
        lang: Language reported to the API.
        timeout: HTTP timeout in seconds.
    """

    def __init__(
        self,
        profile: Profile,
        *,
        transport: httpx.BaseTransport | None = None,
        timezone: str = "America/Sao_Paulo",
        lang: str = "en_US",
        timeout: float = 30.0,
    ) -> None:
        """Create the client and its HTTP session."""
        self.profile = profile
        self.signer = ThingSigner(profile)
        self.endpoint = profile.endpoint
        self.timezone = timezone
        self.lang = lang
        self.sid: str | None = None
        self.ecode: str | None = None
        self.uid: str | None = None
        self.install_id = hashlib.md5(
            f"tucli-{profile.name}-{uuid.getnode()}".encode()
        ).hexdigest()
        self._http = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={
                "User-Agent": (
                    f"Thing-UA=APP/Android/{profile.app_version}"
                    f"/SDK/{profile.sdk_version}"
                ),
                "Accept-Encoding": "gzip",
            },
        )

    def login(
        self,
        account: str,
        password: str,
        *,
        country_code: str = "55",
    ) -> dict[str, Any]:
        """Log in with email and password.

        Args:
            account: Account email.
            password: Account password.
            country_code: Phone country code of the account region.

        Returns:
            The login response.

        Raises:
            AuthError: When the token or login response is unusable.
            ApiError: When the API rejects the login.
        """
        try:
            token_info = self.call(
                "smartlife.m.user.username.token.get",
                {
                    "countryCode": country_code,
                    "isUid": False,
                    "username": account,
                },
                version="2.0",
                require_sid=False,
            )
        except ApiError as exc:
            if not _should_fallback(exc):
                raise
            token_info = self.call(
                "thing.m.user.email.token.create",
                {"countryCode": country_code, "email": account},
                version="1.0",
                require_sid=False,
            )
        if not isinstance(token_info, dict):
            raise AuthError("token endpoint returned unexpected payload")
        public_key = token_info.get("publicKey") or token_info.get("public_key")
        pb_key = token_info.get("pbKey") or token_info.get("pb_key")
        exponent = str(
            token_info.get("exponent") or token_info.get("expondent") or "65537"
        )
        token = token_info.get("token")
        if (not public_key and not pb_key) or not token:
            raise AuthError("token response missing publicKey/token")
        passwd = _rsa_encrypt_password(
            password,
            public_key=public_key,
            exponent=exponent,
            pb_key=pb_key,
        )
        login_payload: dict[str, Any] = {
            "countryCode": country_code,
            "email": account,
            "ifencrypt": 1,
            "options": '{"group": 1,"mfaCode": ""}',
            "passwd": passwd,
            "token": token,
        }
        try:
            login_info = self.call(
                "smartlife.m.user.email.password.login",
                login_payload,
                version="3.0",
                require_sid=False,
            )
        except ApiError as exc:
            if not _should_fallback(exc):
                raise
            login_payload["username"] = account
            login_info = self.call(
                "thing.m.user.email.password.login",
                login_payload,
                version="1.0",
                require_sid=False,
            )
        if not isinstance(login_info, dict):
            raise AuthError("login returned unexpected payload")
        self.sid = login_info.get("sid")
        self.ecode = (
            login_info.get("ecode")
            or login_info.get("eCode")
            or login_info.get("encryptCode")
        )
        self.uid = login_info.get("uid") or login_info.get("userId")
        domain = login_info.get("domain") or {}
        mobile = domain.get("mobileApiUrl") or login_info.get("mobileApiUrl")
        if mobile:
            self.endpoint = mobile.rstrip("/") + "/api.json"
        if not self.sid or not self.ecode:
            raise AuthError("login succeeded but sid/ecode missing")
        return login_info

    def homes(self) -> Any:
        """List the account homes.

        Returns:
            Raw homes payload.
        """
        return self.call("m.life.home.space.list", None, version="1.0")

    def devices(self, gid: str | int) -> Any:
        """List devices in one home.

        Args:
            gid: Home id.

        Returns:
            Raw devices payload.
        """
        try:
            return self.call(
                "m.life.my.group.device.list",
                {"gid": str(gid)},
                version="2.2",
                gid=gid,
            )
        except ApiError:
            return self.call(
                "thing.m.my.group.device.list",
                {"gid": str(gid)},
                version="1.0",
                gid=gid,
            )

    def device_get(self, dev_id: str) -> Any:
        """Fetch one device detail, including schema and local key.

        Args:
            dev_id: Device id.

        Returns:
            Raw device detail payload.
        """
        return self.call("thing.m.device.get", {"devId": dev_id})

    def dp_get(self, dev_id: str, gw_id: str = "") -> Any:
        """Fetch current data point values.

        Args:
            dev_id: Device id.
            gw_id: Gateway id for sub-devices.

        Returns:
            Raw data point payload.
        """
        try:
            return self.call(
                "s.m.dev.dp.get", {"devId": dev_id, "gwId": gw_id or dev_id}
            )
        except ApiError:
            return self.call(
                "thing.m.device.dp.get", {"devId": dev_id, "gwId": gw_id or ""}
            )

    def dp_publish(
        self,
        dev_id: str,
        dps: dict[str, Any],
        *,
        gw_id: str = "",
    ) -> Any:
        """Publish data point values to a device.

        Args:
            dev_id: Device id.
            dps: Mapping of data point id (as text) to value.
            gw_id: Gateway id for sub-devices.

        Returns:
            Raw publish result.
        """
        return self.call(
            "thing.m.device.dp.publish",
            {
                "devId": dev_id,
                "gwId": gw_id or "",
                "dps": json.dumps(dps, separators=(",", ":")),
            },
        )

    def storage_config(self, dev_id: str) -> dict[str, Any]:
        """Fetch cloud storage credentials for a device.

        Args:
            dev_id: Device id.

        Returns:
            Storage config mapping.

        Raises:
            ApiError: When the config payload is unusable.
        """
        raw = self.call(
            "thing.m.dev.storage.config.get",
            {"type": "Common", "devId": dev_id},
            version="1.0",
        )
        if isinstance(raw, dict) and "result" in raw and "ak" not in raw:
            raw = raw["result"]
        if not isinstance(raw, dict):
            raise ApiError("invalid storage config payload")
        return raw

    def storage_files(
        self,
        dev_id: str,
        *,
        file_type: str = "pic",
        limit: int = 20,
        offset: int = 0,
    ) -> Any:
        """List files a device stored in the cloud.

        Args:
            dev_id: Device id.
            file_type: File type filter.
            limit: Page size.
            offset: Page offset.

        Returns:
            Raw file list payload.
        """
        return self.call(
            "thing.m.dev.common.file.list",
            {
                "devId": dev_id,
                "fileType": file_type,
                "limit": limit,
                "offset": offset,
            },
            version="2.0",
        )

    def load_session(self, session: Session) -> None:
        """Adopt a saved session.

        Args:
            session: Session to load.
        """
        self.sid = session.sid
        self.ecode = session.ecode
        self.uid = session.uid
        if session.endpoint:
            self.endpoint = session.endpoint
        if session.device_id:
            self.install_id = session.device_id

    def export_session(self) -> Session:
        """Return the current session for saving.

        Returns:
            The session.

        Raises:
            AuthError: When not logged in.
        """
        if not self.sid or not self.ecode:
            raise AuthError("no active session: run `tucli login` first")
        return Session(
            sid=self.sid,
            ecode=self.ecode,
            uid=self.uid,
            endpoint=self.endpoint,
            device_id=self.install_id,
        )

    def call(
        self,
        action: str,
        payload: dict[str, Any] | None = None,
        *,
        version: str = "1.0",
        gid: str | int | None = None,
        require_sid: bool = True,
    ) -> Any:
        """Call one mobile API method.

        Args:
            action: Method name, for example ``thing.m.device.get``.
            payload: JSON payload, encrypted into ``postData``.
            version: Method version.
            gid: Home id, when the method needs it as a parameter.
            require_sid: Whether a login session is required.

        Returns:
            The unwrapped result.

        Raises:
            AuthError: When a session is required and missing.
            ApiError: When the API reports an error.
        """
        if require_sid and not self.sid:
            raise AuthError("login required: run `tucli login` first")
        profile = self.profile
        request_id = str(uuid.uuid4())
        aes_key = self.signer.derive_aes_key(request_id, self.ecode)
        params: dict[str, str] = {
            "a": action,
            "v": version,
            "clientId": profile.app_key,
            "os": "Android",
            "appVersion": profile.app_version,
            "appRnVersion": "5.99",
            "channel": profile.channel,
            "osSystem": "13",
            "sdkVersion": profile.sdk_version,
            "deviceCoreVersion": profile.sdk_version,
            "platform": "Pixel 6",
            "timeZoneId": self.timezone,
            "cp": "gzip",
            "nd": "1",
            "lang": self.lang,
            "ttid": profile.ttid,
            "et": "3",
            "chKey": self.signer.channel_key(),
            "deviceId": self.install_id,
            "time": str(int(time.time())),
            "requestId": request_id,
            "bizData": json.dumps(
                {
                    "brand": "google",
                    "customDomainSupport": "1",
                    "nd": "1",
                    "sdkInt": "33",
                },
                separators=(",", ":"),
            ),
        }
        if self.sid:
            params["sid"] = self.sid
        if gid is not None:
            params["gid"] = str(gid)
        if payload is not None:
            body = json.dumps(
                payload, separators=(",", ":"), ensure_ascii=False
            ).encode()
            params["postData"] = base64.b64encode(
                aes_gcm_encrypt(aes_key, body)
            ).decode()
        params["sign"] = self.signer.sign(canonical_string(params))

        response = self._http.post(self.endpoint, data=params)
        response.raise_for_status()
        envelope = response.json()
        if not envelope.get("success", True) and "result" not in envelope:
            raise ApiError(
                envelope.get("errorMsg") or "request failed",
                code=envelope.get("errorCode"),
                payload=envelope,
            )
        result = envelope.get("result")
        if isinstance(result, str) and result:
            try:
                plain = aes_gcm_decrypt(aes_key, base64.b64decode(result))
                with contextlib.suppress(OSError):
                    plain = gzip.decompress(plain)
                return _unwrap(json.loads(plain.decode()))
            except ApiError:
                raise
            except Exception:
                try:
                    return _unwrap(json.loads(result))
                except json.JSONDecodeError:
                    return result
        if isinstance(result, (dict, list)):
            return _unwrap(result)
        return result if result is not None else envelope

    def close(self) -> None:
        """Close the HTTP session."""
        self._http.close()

    def __enter__(self) -> TuyaClient:
        """Enter the context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Close the HTTP session on exit."""
        self.close()


_NO_FALLBACK_CODES = {
    "REQUEST_TOO_FREQUENTLY_PLEASE_TRY_AGAIN_LATER",
    "USER_PASSWD_WRONG",
    "USER_SESSION_INVALID",
    "USER_SESSION_LOSS",
    "PERMISSION_DENIED",
    "SIGN_INVALID",
    "SING_VALIDATE_FALED",
    "REMOTE_API_PARAM_ALL_INPUT_LOSS",
}


def _should_fallback(exc: ApiError) -> bool:
    code = (exc.code or "").upper()
    return code not in _NO_FALLBACK_CODES and "TOO_FREQUENT" not in code


def _unwrap(data: Any) -> Any:
    """Peel ``{success, result, t}`` envelopes after decryption."""
    current = data
    for _ in range(3):
        if not isinstance(current, dict):
            break
        if current.get("success") is False:
            raise ApiError(
                current.get("errorMsg") or "request failed",
                code=current.get("errorCode"),
                payload=current,
            )
        inner = current.get("result")
        if isinstance(inner, (dict, list)) and (
            "success" in current or "status" in current or "t" in current
        ):
            current = inner
            continue
        break
    return current


def _rsa_encrypt_password(
    password: str,
    *,
    public_key: str | None = None,
    exponent: str = "65537",
    pb_key: str | None = None,
) -> str:
    """Encrypt the MD5 hex of the password with RSA PKCS#1 v1.5."""
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.hazmat.primitives.serialization import load_der_public_key

    md5_hex = hashlib.md5(password.encode("utf-8")).hexdigest().encode("ascii")
    if pb_key:
        der = base64.b64decode("".join(pb_key.split()))
        key = load_der_public_key(der)
    else:
        if not public_key:
            raise ValueError("publicKey or pbKey required")
        key = rsa.RSAPublicNumbers(
            int(exponent), _parse_rsa_modulus(public_key)
        ).public_key()
    if not isinstance(key, rsa.RSAPublicKey):
        raise ValueError("token public key is not RSA")
    return key.encrypt(md5_hex, padding.PKCS1v15()).hex()


def _parse_rsa_modulus(public_key: str) -> int:
    """Parse an RSA modulus given as decimal or hex text."""
    cleaned = public_key.strip()
    if re.fullmatch(r"[0-9]+", cleaned):
        return int(cleaned, 10)
    if cleaned.lower().startswith("0x"):
        return int(cleaned, 16)
    return int(cleaned, 16)
