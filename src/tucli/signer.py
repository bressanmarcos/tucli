"""ThingClips mobile request signing and the AES-GCM envelope (et=3).

The scheme, as used by every white-label app on the platform: requests
carry a canonical string of selected parameters, signed with
HMAC-SHA256 keyed by SHA256 of the master material ``G``. ``G`` joins the
package name, the colon-separated uppercase certificate hash, the
bitmap key (raw bytes when stored as hex) and the app secret with
underscores. Payloads are AES-GCM encrypted with a per-request key
derived from ``G`` and the session encryption code.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tucli.config import Profile

SIGN_KEYS = {
    "a",
    "v",
    "lat",
    "lon",
    "lang",
    "deviceId",
    "appVersion",
    "ttid",
    "isH5",
    "h5Token",
    "os",
    "clientId",
    "postData",
    "time",
    "requestId",
    "et",
    "n4h5",
    "sid",
    "chKey",
    "sp",
}


class ThingSigner:
    """Signer for one app profile.

    Args:
        profile: App credentials and identity.
    """

    def __init__(self, profile: Profile) -> None:
        """Store the profile."""
        self.profile = profile

    def sign(self, canonical: str) -> str:
        """Sign a canonical string.

        Args:
            canonical: Output of :func:`canonical_string`.

        Returns:
            Hex HMAC-SHA256 signature.
        """
        return hmac.new(
            self._signing_key(), canonical.encode(), hashlib.sha256
        ).hexdigest()

    def channel_key(self) -> str:
        """Compute the ``chKey`` request parameter.

        Returns:
            Eight hex chars derived from the app key and certificate.
        """
        cert_msg = f"{self.profile.package}_{colon_hex(self.profile.cert_sha256)}"
        return hmac.new(
            self.profile.app_key.encode(), cert_msg.encode(), hashlib.sha256
        ).hexdigest()[8:16]

    def derive_aes_key(self, request_id: str, ecode: str | None = None) -> bytes:
        """Derive the per-request AES key.

        Args:
            request_id: The request UUID.
            ecode: Session encryption code, when logged in.

        Returns:
            Sixteen ASCII bytes used as the AES-128 key.
        """
        material = self.master_material()
        message = material if not ecode else material + b"_" + ecode.encode()
        digest = hmac.new(request_id.encode(), message, hashlib.sha256).hexdigest()
        return digest[:16].encode("ascii")

    def bmp_material(self) -> bytes:
        """Return the bitmap key in master-material form.

        Returns:
            Raw bytes when the stored key is 64 hex chars, else its
            UTF-8 encoding.
        """
        key = self.profile.bmp_key.strip()
        if _HEX64.match(key):
            return bytes.fromhex(key)
        return key.encode()

    def master_material(self) -> bytes:
        """Assemble the master material ``G``.

        Returns:
            ``package_certColonUpper_bmpKey_appSecret`` as bytes.
        """
        head = f"{self.profile.package}_{colon_hex(self.profile.cert_sha256)}_"
        tail = f"_{self.profile.app_secret}"
        return head.encode() + self.bmp_material() + tail.encode()

    def _signing_key(self) -> bytes:
        return hashlib.sha256(self.master_material()).digest()


def canonical_string(params: dict[str, str]) -> str:
    """Build the signed canonical string from request parameters.

    Args:
        params: Request parameters.

    Returns:
        ``key=value`` pairs joined by ``||``, sorted by key, restricted
        to the signed key set.
    """
    parts: list[str] = []
    for key in sorted(params):
        if key not in SIGN_KEYS:
            continue
        value = params[key]
        if not value:
            continue
        if key == "postData":
            value = swap_md5_hex(value)
        parts.append(f"{key}={value}")
    return "||".join(parts)


def aes_gcm_encrypt(key: bytes, payload: bytes) -> bytes:
    """Encrypt with AES-GCM, nonce prepended.

    Args:
        key: AES key.
        payload: Plaintext.

    Returns:
        ``nonce + ciphertext + tag``.
    """
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, payload, None)


def aes_gcm_decrypt(key: bytes, blob: bytes) -> bytes:
    """Decrypt an AES-GCM blob with prepended nonce.

    Args:
        key: AES key.
        blob: Output of :func:`aes_gcm_encrypt`.

    Returns:
        Plaintext.
    """
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(key).decrypt(blob[:12], blob[12:], None)


def colon_hex(cert_sha256_hex: str) -> str:
    """Format a certificate hash as colon-separated uppercase hex.

    Args:
        cert_sha256_hex: Hash with or without colons, any case.

    Returns:
        The ``AA:BB:...`` form used in the master material.
    """
    cleaned = cert_sha256_hex.replace(":", "").strip().lower()
    return ":".join(cleaned[i : i + 2] for i in range(0, len(cleaned), 2)).upper()


def swap_md5_hex(value: str) -> str:
    """Return the MD5 hex digest with its 8-char blocks swapped.

    Args:
        value: Text to digest.

    Returns:
        The swapped digest used for ``postData`` in the canonical string.
    """
    digest = hashlib.md5(value.encode()).hexdigest()
    return digest[8:16] + digest[0:8] + digest[24:32] + digest[16:24]


_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
