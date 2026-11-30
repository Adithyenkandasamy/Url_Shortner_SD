"""Base62 encoding and decoding implementation.

Alphabet: 0-9, a-z, A-Z (length: 62).
Provides pure, deterministic conversion between non-negative integers and Base62 strings,
plus random Base62 short code generation.
"""

import secrets

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = len(ALPHABET)  # 62
CHAR_TO_INDEX = {char: idx for idx, char in enumerate(ALPHABET)}


def encode_base62(num: int) -> str:
    """Encode a non-negative integer into a Base62 string.

    Args:
        num: Non-negative integer to encode.

    Returns:
        Base62 encoded string.

    Raises:
        TypeError: If num is not an integer.
        ValueError: If num is negative.
    """
    if not isinstance(num, int) or isinstance(num, bool):
        raise TypeError(f"Expected int, got {type(num).__name__}")
    if num < 0:
        raise ValueError("Cannot encode negative integers to Base62")
    if num == 0:
        return ALPHABET[0]

    chars = []
    current = num
    while current > 0:
        current, remainder = divmod(current, BASE)
        chars.append(ALPHABET[remainder])

    return "".join(reversed(chars))


def decode_base62(code: str) -> int:
    """Decode a Base62 string into a non-negative integer.

    Args:
        code: Base62 encoded string.

    Returns:
        Decoded integer.

    Raises:
        TypeError: If code is not a string.
        ValueError: If code is empty or contains characters outside the Base62 alphabet.
    """
    if not isinstance(code, str):
        raise TypeError(f"Expected str, got {type(code).__name__}")
    if not code:
        raise ValueError("Cannot decode empty Base62 string")

    result = 0
    for char in code:
        if char not in CHAR_TO_INDEX:
            raise ValueError(f"Invalid character '{char}' in Base62 string")
        result = result * BASE + CHAR_TO_INDEX[char]

    return result


def generate_random_base62(length: int = 7) -> str:
    """Generate a cryptographically random Base62 alphanumeric string.

    Args:
        length: Number of characters to generate (must be >= 1).

    Returns:
        Random Base62 string using 0-9, a-z, A-Z.
    """
    if length < 1:
        raise ValueError("Short code length must be at least 1")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))
