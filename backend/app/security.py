"""Password hashing, session tokens and a small login rate limiter (standard library only)."""
import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from . import config

# scrypt parameters (OWASP-recommended range for interactive logins)
_N, _R, _P = 2 ** 15, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024, dklen=32)
    return "scrypt${}${}${}${}${}".format(_N, _R, _P, base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt_b64, digest_b64 = stored.split("$")
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(digest_b64)
        digest = hashlib.scrypt(password.encode(), salt=salt, n=int(n), r=int(r), p=int(p),
                                maxmem=64 * 1024 * 1024, dklen=len(expected))
    except Exception:
        return False
    return hmac.compare_digest(digest, expected)


# Used when the email doesn't exist, so a login takes the same time either way.
DUMMY_HASH = hash_password("not-a-real-password")


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    """Only the hash is stored, so a leaked database cannot be used to log in."""
    return hashlib.sha256(token.encode()).hexdigest()


class LoginLimiter:
    """Blocks an (email, ip) pair after too many failed logins in a time window."""

    def __init__(self):
        self._fails = defaultdict(deque)

    def _prune(self, key):
        q, cutoff = self._fails[key], time.time() - config.LOGIN_WINDOW_SECONDS
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def blocked(self, key) -> bool:
        return len(self._prune(key)) >= config.LOGIN_MAX_FAILURES

    def record_failure(self, key):
        self._prune(key).append(time.time())

    def reset(self, key):
        self._fails.pop(key, None)


login_limiter = LoginLimiter()
