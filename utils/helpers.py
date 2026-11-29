"""Input validation shared by Mesa CLI, GUI and OSINT checks."""

import re


def is_valid_email(email: str) -> bool:
    """Temel e-posta formatı doğrulaması."""
    if not 3 <= len(email) <= 254:
        return False
    pattern = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
    return re.fullmatch(pattern, email) is not None


def is_valid_username_query(username: str) -> bool:
    """URL ve terminal çıktısı için makul uzunlukta, yazdırılabilir hedef doğrular."""
    value = username.strip()
    return 1 <= len(value) <= 100 and all(character.isprintable() for character in value)
