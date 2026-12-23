"""Encryption of secrets kept in the database (Gmail tokens, authenticator keys)."""
from __future__ import annotations

import os
import threading
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class SecretBox:
    """The key lives in its own file or in an environment variable, so a copy of the database alone reveals none of them."""

    def __init__(self, key_file: Path, key: str = ""):
        self.key_file, self.key = Path(key_file), key
        self._cipher: Fernet | None = None
        self._lock = threading.Lock()

    def _fernet(self) -> Fernet:
        with self._lock:
            if self._cipher is None and self.key:
                self._cipher = Fernet(self.key.encode())
            if self._cipher is None:
                try:
                    with os.fdopen(os.open(self.key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
                        handle.write(Fernet.generate_key())
                except FileExistsError:
                    pass
                self._cipher = Fernet(self.key_file.read_bytes().strip())
            return self._cipher

    def seal(self, value: str) -> str:
        return self._fernet().encrypt(value.encode()).decode()

    def open(self, value: str) -> str | None:
        """None when the value was sealed with another key or damaged."""
        try:
            return self._fernet().decrypt(value.encode()).decode()
        except (InvalidToken, ValueError):
            return None
