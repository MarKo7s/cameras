"""Xenics serial protocol — register read/write over a camera-link serial port."""

from __future__ import annotations

import struct
from typing import Any

from . import _xenics_serial as _xsp

lib = _xsp.lib

STX = 0x02
CR = 0x0D
DLE = 0x10
ETB = 0x17


def readcmd(register: int, resend: bool = False, length: int = 64, reqid: int = 0) -> bytes:
    packet = struct.pack("<BBH II", reqid, 0x82, 8, register, length)
    crc = lib.xspAddCRC8(packet, len(packet), 0xFF)
    packet += struct.pack("<B", crc)
    lenstuff = (
        packet.count(STX)
        + packet.count(ETB)
        + packet.count(DLE)
        + packet.count(CR)
        + len(packet)
    )
    stuffed_packet = bytes(lenstuff)
    lib.memcpy_stuff(stuffed_packet, packet, len(packet))
    return struct.pack("B", STX) + stuffed_packet + struct.pack("B", ETB)


def writecmd(
    register: int,
    payload: bytes,
    resend: bool = False,
    length: int = 64,
    reqid: int = 0,
) -> bytes:
    packet = struct.pack("<BBH I", reqid, 0x81, 4 + len(payload), register)
    packet += payload
    crc = lib.xspAddCRC8(packet, len(packet), 0xFF)
    packet += struct.pack("<B", crc)
    lenstuff = (
        packet.count(STX)
        + packet.count(ETB)
        + packet.count(DLE)
        + packet.count(CR)
        + len(packet)
    )
    stuffed_packet = bytes(lenstuff)
    lib.memcpy_stuff(stuffed_packet, packet, len(packet))
    return struct.pack("B", STX) + stuffed_packet + struct.pack("B", ETB)


class XenicsSerial:
    """Generic Xenics register interface. Pass a per-camera ``cmdl`` register map."""

    def __init__(self, camera=None, cmdl: dict | None = None):
        if cmdl is None:
            raise ValueError("cmdl register map is required")
        self.camera = camera
        self.reqid = 1
        self.cmdl = cmdl
        if camera is not None:
            self.flush()

        for name, cmd in cmdl.items():

            def makecmds(cmd):
                def setcmd(self, value):
                    return self.writeRegister(cmd, value)

                def getcmd(self):
                    return self.queryRegister(cmd)

                return setcmd, getcmd

            setcmd, getcmd = makecmds(cmd)
            if "W" in cmd[2]:
                setattr(self, "set" + name, setcmd.__get__(self, self.__class__))
            if "R" in cmd[2]:
                setattr(self, "get" + name, getcmd.__get__(self, self.__class__))

    def DLEREAD(self, length: int) -> bytearray:
        result = bytearray(length)
        offset = 0
        for i in range(length):
            self.camera._wait(1)
            by = self.camera._read(1)
            if by[0] == DLE:
                offset += 1
                by = self.camera._read(1)
            result[i - offset] = by[0]
        else:
            return result
        print("oops", result)
        return result[:i]

    def readAllPacket(self):
        camera = self.camera
        packet = bytearray(1080)
        camera._wait(1)
        junk = camera._read(1)
        idx = 0
        if junk[0] == STX:
            while True:
                camera._wait(1)
                by = camera._read(1)
                if by[0] == DLE:
                    camera._wait(1)
                    by = camera._read(1)
                if by[0] == ETB:
                    break
                packet[idx] = by[0]
                idx += 1
            packet = packet[:idx]
            header = packet[:4]
            rrid, ack, pl = struct.unpack("<BBH", header)
            if ack in (0x6, 0x15):
                payload = packet[4:-1]
            else:
                payload = b""
            return rrid, payload

    def readPacket(self):
        camera = self.camera
        camera._wait(1)
        junk = camera._read(1)
        rrid = -1
        payload = b""
        if junk[0] == STX:
            camera._wait(4)
            header = self.DLEREAD(4)
            rrid, ack, pl = struct.unpack("<BBH", header)
            if ack == 0x6:
                camera._wait(pl)
                payload = self.DLEREAD(pl)
                self.DLEREAD(1)
                camera._read(1)
                camera._waiting()
            elif ack == 0x15:
                camera._wait(pl)
                payload = self.DLEREAD(pl)
                self.DLEREAD(1)
                camera._read(1)
            else:
                payload = b""
        else:
            raise RuntimeError("NO STX")
        return rrid, payload

    def flush(self) -> None:
        camera = self.camera
        tr = camera._waiting()
        camera._read(tr, 10)

    def queryRegister(self, cmd):
        self.flush()
        self.reqid += 1
        if self.reqid in [ETB, STX, DLE, CR]:
            self.reqid += 1
        self.reqid %= 256
        camera = self.camera
        register, length, rw, packer = cmd
        pckt = readcmd(register, length=length // 4, reqid=self.reqid)
        camera._write(pckt)
        for _ in range(3):
            rrid, payload = self.readAllPacket()
            if rrid == self.reqid:
                return packer.unpack(payload)
        raise RuntimeError("queryRegister: no matching response")

    def writeRegister(self, cmd, payload: Any):
        self.reqid += 1
        if self.reqid == ETB:
            self.reqid += 1
        self.reqid %= 256
        camera = self.camera
        try:
            register, length, rw, packer = cmd
        except Exception:
            register, length, rw, packer = self.cmdl[cmd._Pname]
        payload = packer.pack(payload)
        pckt = writecmd(register, payload, reqid=self.reqid)
        camera._write(pckt)
        return self.readAllPacket()


# Back-compat alias matching the historical class name
xenicsSerial = XenicsSerial
