"""Profile configuration: credentials from ``.env``, state under XDG config.

A profile is one white-label app (Smart Life by default). Credentials come
from environment variables or a ``.env`` file; tucli ships with none.
Session and selection state live in ``~/.config/tucli/<profile>/``.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tucli.errors import ConfigError

ENV_KEYS = (
    "TUCLI_APP_PACKAGE",
    "TUCLI_APP_VERSION",
    "TUCLI_TTID",
    "TUCLI_CHANNEL",
    "TUCLI_APP_KEY",
    "TUCLI_APP_SECRET",
    "TUCLI_CERT_SHA256",
    "TUCLI_BMP_KEY",
    "TUCLI_SDK_VERSION",
    "TUCLI_ENDPOINT",
)

REQUIRED_KEYS = (
    "TUCLI_APP_PACKAGE",
    "TUCLI_APP_KEY",
    "TUCLI_APP_SECRET",
    "TUCLI_CERT_SHA256",
    "TUCLI_BMP_KEY",
)


@dataclass
class Profile:
    """Credentials and identity of one white-label app.

    Attributes:
        name: Profile name, used for state files.
        package: Android package name of the app.
        app_key: App key compiled into the APK.
        app_secret: App secret compiled into the APK.
        cert_sha256: SHA-256 of the APK signing certificate, hex.
        bmp_key: Key decoded from ``assets/t_s.bmp``.
        app_version: App version reported to the API.
        sdk_version: ThingClips SDK version reported to the API.
        ttid: Tracking id reported to the API.
        channel: Channel reported to the API.
        endpoint: Mobile API endpoint URL.
    """

    name: str = "smartlife"
    package: str = ""
    app_key: str = ""
    app_secret: str = ""
    cert_sha256: str = ""
    bmp_key: str = ""
    app_version: str = "7.14.0"
    sdk_version: str = "7.13.0"
    ttid: str = ""
    channel: str = "oem"
    endpoint: str = "https://a1-us.iotbing.com/api.json"

    def missing(self) -> list[str]:
        """List required credential fields that are empty.

        Returns:
            Names of the missing environment keys.
        """
        fields = {
            "TUCLI_APP_PACKAGE": self.package,
            "TUCLI_APP_KEY": self.app_key,
            "TUCLI_APP_SECRET": self.app_secret,
            "TUCLI_CERT_SHA256": self.cert_sha256,
            "TUCLI_BMP_KEY": self.bmp_key,
        }
        return [key for key in REQUIRED_KEYS if not fields[key]]

    def require_complete(self) -> None:
        """Raise when required credentials are missing.

        Raises:
            ConfigError: Listing the missing keys and how to provide them.
        """
        missing = self.missing()
        if missing:
            raise ConfigError(
                "missing credentials: "
                + ", ".join(missing)
                + ". Run `tucli setup <app.apk>` or fill in .env "
                + f"(see .env.example; profile file: {env_path(self.name)})"
            )

    @property
    def state_dir(self) -> Path:
        """Directory holding this profile's session and state."""
        return config_home() / self.name

    @property
    def session_path(self) -> Path:
        """Path of the saved session file."""
        return self.state_dir / "session.json"

    @property
    def state_path(self) -> Path:
        """Path of the saved selection state file."""
        return self.state_dir / "state.json"


@dataclass
class Session:
    """Saved login session.

    Attributes:
        sid: Session id from the login response.
        ecode: Encryption code from the login response.
        uid: User id, when reported.
        endpoint: Mobile API endpoint for this account's region.
        device_id: Install id used for requests.
    """

    sid: str
    ecode: str
    uid: str | None = None
    endpoint: str | None = None
    device_id: str | None = None

    def save(self, path: Path) -> Path:
        """Save the session as JSON with mode 600.

        Args:
            path: Destination file.

        Returns:
            The written path.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        path.chmod(0o600)
        return path

    @classmethod
    def load(cls, path: Path) -> Session | None:
        """Load a saved session.

        Args:
            path: Session file.

        Returns:
            The session, or ``None`` when missing or unreadable.
        """
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not data.get("sid") or not data.get("ecode"):
            return None
        return cls(
            sid=data["sid"],
            ecode=data["ecode"],
            uid=data.get("uid"),
            endpoint=data.get("endpoint"),
            device_id=data.get("device_id"),
        )


@dataclass
class State:
    """Saved selection state for a profile.

    Attributes:
        device_id: Currently selected device, set by ``tucli use``.
        device_name: Name of the selected device at selection time.
        home_id: Home of the selected device, when known.
        extra: Free-form extra state.
    """

    device_id: str | None = None
    device_name: str | None = None
    home_id: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def save(self, path: Path) -> Path:
        """Save the state as JSON with mode 600.

        Args:
            path: Destination file.

        Returns:
            The written path.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        path.chmod(0o600)
        return path

    @classmethod
    def load(cls, path: Path) -> State:
        """Load saved state, defaulting to empty.

        Args:
            path: State file.

        Returns:
            The state.
        """
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        return cls(
            device_id=data.get("device_id"),
            device_name=data.get("device_name"),
            home_id=data.get("home_id"),
            extra=data.get("extra") or {},
        )


def load_profile(name: str = "smartlife") -> Profile:
    """Load a profile from the environment and ``.env`` files.

    Precedence: environment variables, then ``./.env``, then
    ``~/.config/tucli/<profile>.env``, then ``~/.config/tucli/.env``.

    Args:
        name: Profile name.

    Returns:
        The profile, possibly with empty credential fields.
    """
    values: dict[str, str] = {}
    for path in (config_home() / ".env", env_path(name), Path.cwd() / ".env"):
        values.update(read_env_file(path))
    for key in ENV_KEYS:
        if os.environ.get(key):
            values[key] = os.environ[key]
    profile = Profile(
        name=name,
        package=values.get("TUCLI_APP_PACKAGE", ""),
        app_key=values.get("TUCLI_APP_KEY", ""),
        app_secret=values.get("TUCLI_APP_SECRET", ""),
        cert_sha256=values.get("TUCLI_CERT_SHA256", ""),
        bmp_key=values.get("TUCLI_BMP_KEY", ""),
        channel=values.get("TUCLI_CHANNEL") or "oem",
    )
    if values.get("TUCLI_APP_VERSION"):
        profile.app_version = values["TUCLI_APP_VERSION"]
    if values.get("TUCLI_SDK_VERSION"):
        profile.sdk_version = values["TUCLI_SDK_VERSION"]
    if values.get("TUCLI_ENDPOINT"):
        profile.endpoint = values["TUCLI_ENDPOINT"]
    profile.ttid = values.get("TUCLI_TTID") or (
        f"sdk_international@{profile.app_key}" if profile.app_key else ""
    )
    return profile


def write_env_file(path: Path, values: dict[str, str]) -> Path:
    """Write credential values to a ``.env`` file with mode 600.

    Args:
        path: Destination file.
        values: ``TUCLI_*`` values to write.

    Returns:
        The written path.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{key}={values.get(key, '')}" for key in ENV_KEYS if key in values]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def env_path(profile: str) -> Path:
    """Return the per-profile ``.env`` path.

    Args:
        profile: Profile name.

    Returns:
        ``~/.config/tucli/<profile>.env``.
    """
    return config_home() / f"{profile}.env"


def config_home() -> Path:
    """Return the tucli config directory.

    Returns:
        ``$XDG_CONFIG_HOME/tucli`` or ``~/.config/tucli``.
    """
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".config"
    return root / "tucli"


def parse_env_text(text: str) -> dict[str, str]:
    """Parse ``KEY=value`` lines from ``.env`` content.

    Args:
        text: File content.

    Returns:
        Mapping of keys to values, quotes stripped.
    """
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def read_env_file(path: Path) -> dict[str, str]:
    """Read a ``.env`` file if it exists.

    Args:
        path: File to read.

    Returns:
        Parsed values, empty when the file is missing.
    """
    if not path.is_file():
        return {}
    return parse_env_text(path.read_text(encoding="utf-8"))
