"""Teacher sign-in.

The teacher password is checked here, on the server, never in the page. Set it with
the TUTOR_HUB_TEACHER_PASSWORD environment variable. If that isn't set, the hub uses
the prototype password, which is stored only as a salted hash below so it doesn't
appear in the code or on the website.

A correct password gives the browser a random session token in an HttpOnly cookie.
Every teacher page and every course-management request checks that token.
Sessions live in memory, so restarting the hub signs teachers out.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time

ENV_VAR = "TUTOR_HUB_TEACHER_PASSWORD"
COOKIE = "th_teacher"
SESSION_HOURS = 12

# PBKDF2-SHA256 hash of the prototype password (see the README).
_SALT = bytes.fromhex("5f0c2a7e9b1d4c3a8e6f2b0d7c1a9e45")
_ROUNDS = 200_000
_DEFAULT_HASH = "3483b30c95bb42beb7742eb8dc75e715a527b4e218802c871832bb5af9b601a8"


def _hash(password: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), _SALT, _ROUNDS).hex()


def check_password(password: str) -> bool:
    env = os.environ.get(ENV_VAR)
    if env:
        return hmac.compare_digest(password.encode(), env.encode())
    return hmac.compare_digest(_hash(password), _DEFAULT_HASH)


class Sessions:
    def __init__(self):
        self.lock = threading.Lock()
        self.tokens: dict[str, float] = {}  # token -> expiry time
        self.failures: list[float] = []     # recent wrong passwords, to slow down guessing

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.tokens[token] = time.time() + SESSION_HOURS * 3600
        return token

    def valid(self, token: str | None) -> bool:
        if not token:
            return False
        with self.lock:
            exp = self.tokens.get(token)
            if exp and exp > time.time():
                return True
            self.tokens.pop(token, None)
            return False

    def end(self, token: str | None) -> None:
        with self.lock:
            self.tokens.pop(token or "", None)

    def too_many_failures(self) -> bool:
        with self.lock:
            now = time.time()
            self.failures = [t for t in self.failures if now - t < 60]
            return len(self.failures) >= 8

    def failed(self) -> None:
        with self.lock:
            self.failures.append(time.time())


def cookie_token(cookie_header: str | None) -> str | None:
    for part in (cookie_header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE:
            return v
    return None
