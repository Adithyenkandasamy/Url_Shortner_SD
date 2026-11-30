"""Unit tests for Base62 encoding and decoding."""

import pytest
from app.domain.value_objects.base62 import encode_base62, decode_base62, ALPHABET


class TestBase62:
    """Test suite for Base62 encoding and decoding."""

    def test_encode_zero(self):
        assert encode_base62(0) == "0"

    def test_decode_zero(self):
        assert decode_base62("0") == 0

    def test_encode_single_digits(self):
        assert encode_base62(1) == "1"
        assert encode_base62(9) == "9"
        assert encode_base62(10) == "a"
        assert encode_base62(35) == "z"
        assert encode_base62(36) == "A"
        assert encode_base62(61) == "Z"

    def test_encode_base_boundary(self):
        assert encode_base62(62) == "10"
        assert encode_base62(63) == "11"
        assert encode_base62(35 * 62 + 35) == "zz"
        assert encode_base62(61 * 62 + 61) == "ZZ"
        assert encode_base62(3844) == "100"

    def test_roundtrip_various_values(self):
        test_values = [
            0, 1, 42, 61, 62, 100, 1000, 1234567, 1000000000, 987654321012345
        ]
        for val in test_values:
            encoded = encode_base62(val)
            decoded = decode_base62(encoded)
            assert decoded == val, f"Failed roundtrip for value {val}: encoded as {encoded}, got {decoded}"

    def test_encode_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="Cannot encode negative integers"):
            encode_base62(-1)
        with pytest.raises(ValueError, match="Cannot encode negative integers"):
            encode_base62(-100)

    def test_encode_invalid_type_raises_type_error(self):
        with pytest.raises(TypeError, match="Expected int"):
            encode_base62("123")  # type: ignore
        with pytest.raises(TypeError, match="Expected int"):
            encode_base62(12.34)  # type: ignore
        with pytest.raises(TypeError, match="Expected int"):
            encode_base62(True)  # type: ignore

    def test_decode_empty_string_raises_value_error(self):
        with pytest.raises(ValueError, match="Cannot decode empty Base62 string"):
            decode_base62("")

    def test_decode_invalid_type_raises_type_error(self):
        with pytest.raises(TypeError, match="Expected str"):
            decode_base62(123)  # type: ignore

    def test_decode_invalid_characters_raises_value_error(self):
        invalid_inputs = ["abc!", "12-3", "hello world", "test@123", "abc#"]
        for inp in invalid_inputs:
            with pytest.raises(ValueError, match="Invalid character"):
                decode_base62(inp)

    def test_all_alphabet_characters_roundtrip(self):
        for idx, char in enumerate(ALPHABET):
            assert encode_base62(idx) == char
            assert decode_base62(char) == idx

    def test_generate_random_base62(self):
        from app.domain.value_objects.base62 import generate_random_base62

        code = generate_random_base62()
        assert len(code) == 7
        assert all(c in ALPHABET for c in code)

        code_10 = generate_random_base62(length=10)
        assert len(code_10) == 10
        assert all(c in ALPHABET for c in code_10)

        with pytest.raises(ValueError, match="at least 1"):
            generate_random_base62(length=0)
