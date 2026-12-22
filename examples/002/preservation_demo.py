"""Synthetic FoxPro 2.x-like byte-layout exercise. No production-file I/O.

This is a teaching fixture, not a general-purpose DBF/FPT reader.
Run: python preservation_demo.py
"""
import hashlib
import struct
import unittest


def fixture():
    """Build an artificial 0xF5 table and FPT with 512-byte blocks."""
    fields = (("CODE", "C", 6), ("NOTE", "M", 10))
    header = bytearray(32)
    header[0] = 0xF5
    header[1:4] = bytes((126, 12, 22))
    struct.pack_into("<IHH", header, 4, 5, 97, 17)
    for name, kind, width in fields:
        descriptor = bytearray(32)
        descriptor[:len(name)] = name.encode("ascii")
        descriptor[11] = ord(kind)
        descriptor[16] = width
        header.extend(descriptor)
    header.extend(b"\r")
    rows = [
        b" 000001" + b"1".rjust(10),
        b"*000002" + b"1".rjust(10),
        b" 000003" + b" " * 10,
        b" 000004" + b"99".rjust(10),
        b" 000005" + b"2".rjust(10),
    ]
    dbf = bytes(header) + b"".join(rows) + b"\x1a"
    fpt = bytearray(1536)
    struct.pack_into(">I", fpt, 0, 3)
    struct.pack_into(">H", fpt, 6, 512)
    text = b"Example memo"
    struct.pack_into(">II", fpt, 512, 1, len(text))
    fpt[520:520 + len(text)] = text
    struct.pack_into(">II", fpt, 1024, 1, 0)
    return dbf, bytes(fpt)


def split_fixture_dbf(data):
    """Strict profile: 0xF5, exactly two known fields, fixed record geometry."""
    if len(data) < 32 or data[0] != 0xF5:
        raise ValueError("unsupported table profile")
    count, start, width = struct.unpack_from("<IHH", data, 4)
    if (start, width) != (97, 17) or len(data) < start:
        raise ValueError("unsupported or truncated header")
    for offset, name, typ, length in [(32, b"CODE", 67, 6), (64, b"NOTE", 77, 10)]:
        if (data[offset:offset+11].split(b"\0", 1)[0],
                data[offset+11], data[offset+16]) != (name, typ, length):
            raise ValueError("unexpected field descriptor")
    if data[96] != 13:
        raise ValueError("missing descriptor terminator")
    end = start + count * width
    if end > len(data):
        raise ValueError("declared records exceed file size")
    header, trailer = data[:start], data[end:]
    if trailer not in (b"", b"\x1a"):
        raise ValueError("unexpected trailer; preserve source and investigate")
    records = [data[i:i+width] for i in range(start, end, width)]
    if any(row[0] not in (0x20, 0x2A) for row in records):
        raise ValueError("unknown deletion marker")
    return header, records, trailer


def resolve_memo(pointer, fpt):
    """Fixture-only ASCII M(10) + 512-byte block profile, text type 1."""
    if len(pointer) != 10:
        return "invalid_pointer", None
    token = pointer.strip(b" ")
    if not token:
        return "no_pointer", None
    if not token.isdigit():
        return "invalid_pointer", None
    block = int(token)
    if block == 0:
        return "no_pointer", None
    if fpt is None:
        return "missing_sidecar", None
    if len(fpt) < 512 or struct.unpack_from(">H", fpt, 6)[0] != 512:
        return "unsupported_fpt", None
    pos = block * 512
    if pos < 512 or pos + 8 > len(fpt):
        return "out_of_bounds", None
    kind, length = struct.unpack_from(">II", fpt, pos)
    if length > len(fpt) - pos - 8:
        return "truncated_memo", None
    if kind != 1:
        return "unsupported_type", None
    if length > 1024 * 1024:
        return "size_limit", None
    return "resolved", fpt[pos+8:pos+8+length]


class PreservationTests(unittest.TestCase):
    def setUp(self):
        self.dbf, self.fpt = fixture()
        self.header, self.rows, self.trailer = split_fixture_dbf(self.dbf)

    def test_roundtrip(self):
        restored = self.header + b"".join(self.rows) + self.trailer
        self.assertEqual(restored, self.dbf)
        self.assertEqual(hashlib.sha256(restored).digest(),
                         hashlib.sha256(self.dbf).digest())

    def test_deleted_retained(self):
        self.assertEqual(len(self.rows), 5)
        self.assertEqual(sum(r[0] == 0x2A for r in self.rows), 1)

    def test_shared_reference(self):
        self.assertEqual(resolve_memo(self.rows[0][7:], self.fpt),
                         ("resolved", b"Example memo"))
        self.assertEqual(self.rows[0][7:], self.rows[1][7:])

    def test_blank_pointer(self):
        self.assertEqual(resolve_memo(self.rows[2][7:], self.fpt), ("no_pointer", None))

    def test_out_of_bounds(self):
        self.assertEqual(resolve_memo(self.rows[3][7:], self.fpt), ("out_of_bounds", None))

    def test_zero_length_payload(self):
        self.assertEqual(resolve_memo(self.rows[4][7:], self.fpt), ("resolved", b""))

    def test_missing_sidecar(self):
        self.assertEqual(resolve_memo(self.rows[0][7:], None), ("missing_sidecar", None))

    def test_invalid_pointer(self):
        self.assertEqual(resolve_memo(b"garbage   ", self.fpt), ("invalid_pointer", None))

    def test_truncated_table(self):
        with self.assertRaises(ValueError):
            split_fixture_dbf(self.dbf[:-10])

    def test_record_count_mismatch(self):
        changed = bytearray(self.dbf)
        struct.pack_into("<I", changed, 4, 4)
        with self.assertRaises(ValueError):
            split_fixture_dbf(changed)

    def test_unsupported_blocksize(self):
        edited = bytearray(self.fpt)
        struct.pack_into(">H", edited, 6, 64)
        self.assertEqual(resolve_memo(self.rows[0][7:], edited), ("unsupported_fpt", None))

    def test_memo_truncated(self):
        edited = bytearray(self.fpt)
        struct.pack_into(">I", edited, 516, 9000)
        self.assertEqual(resolve_memo(self.rows[0][7:], edited), ("truncated_memo", None))

    def test_other_memo_type(self):
        edited = bytearray(self.fpt)
        struct.pack_into(">I", edited, 512, 99)
        self.assertEqual(resolve_memo(self.rows[0][7:], edited), ("unsupported_type", None))

    def test_unknown_marker(self):
        edited = bytearray(self.dbf)
        edited[97] = 0
        with self.assertRaises(ValueError):
            split_fixture_dbf(edited)


if __name__ == "__main__":
    unittest.main(verbosity=2)
