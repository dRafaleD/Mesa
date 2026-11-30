"""Fingerprint the exact bytes of a saved local case."""

import hashlib
import hmac
from pathlib import Path
import re

from utils.language import message
from utils.research import read_case_bytes


def fingerprint_case(path: Path, expected: str | None = None) -> dict:
    if expected is not None:
        expected = expected.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError(message(
                "Expected SHA-256 must contain 64 hexadecimal characters.",
                "Beklenen SHA-256 özeti 64 onaltılık karakter içermeli.",
            ))
    if not path.is_file():
        raise ValueError(message("Choose a readable case file.", "Okunabilir bir vaka dosyası seçin."))
    raw = read_case_bytes(path)
    digest = hashlib.sha256(raw).hexdigest()
    matches = None if expected is None else hmac.compare_digest(digest, expected)
    return {
        "schema_version": 1,
        "type": "mesa_case_fingerprint",
        "algorithm": "sha256",
        "sha256": digest,
        "size_bytes": len(raw),
        "matches": matches,
    }


def case_fingerprint_text(result: dict) -> str:
    states = {
        None: message("Fingerprint calculated", "Dosya özeti hesaplandı"),
        True: message("Fingerprint matches", "Dosya özeti eşleşiyor"),
        False: message("Fingerprint differs", "Dosya özeti farklı"),
    }
    report = [
        states[result["matches"]],
        message("File size: {size} bytes", "Dosya boyutu: {size} bayt", size=result["size_bytes"]),
        "SHA-256",
        result["sha256"],
    ]
    return "\n".join(report)
