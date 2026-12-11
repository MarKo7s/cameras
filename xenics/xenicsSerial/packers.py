"""Register value packers and bit helpers for Xenics serial protocol."""

from __future__ import annotations

import struct


class IntPacker:
    type = "int"

    @staticmethod
    def unpack(ba: bytes):
        return struct.unpack("<I", ba)[0]

    @staticmethod
    def pack(i: int) -> bytes:
        return struct.pack("<I", i)


class StringPacker:
    type = "str"

    @staticmethod
    def unpack(ba: bytes):
        return ba.decode()

    @staticmethod
    def pack(i) -> bytes | str:
        return i


def changemaskedregister(reg: int, bit: int, value: int) -> int:
    value = value & 1
    mask = 1 << bit
    notmask = 0xFFFFFFFF ^ mask
    return (reg & notmask) | (value << bit)
