"""Build the Xenics serial CFFI extension into this package directory."""

from __future__ import annotations

from pathlib import Path

import cffi

HERE = Path(__file__).resolve().parent

ffi = cffi.FFI()
ffi.cdef(
    """
typedef unsigned char  byte;
typedef unsigned short word;
typedef unsigned long  dword;

dword memcpy_stuff(byte*  ,  byte* , dword );
dword memcpy_unstuff(byte*,  byte *, dword);
byte xspAddCRC8(byte*     ,   dword, byte);
byte xspAddCRC8_2(byte*     ,   dword, byte);
"""
)

csource = r"""
typedef unsigned char  byte;
typedef unsigned short word;
typedef unsigned long  dword;

typedef enum
{
    STX = 0x02,
     CR = 0x0D,
    DLE = 0x10,
    ETB = 0x17
} xspAsciiCode;

dword memcpy_stuff(byte* dst, byte * src, dword len)
{
    dword x = 0, offset = 0;

    if (src && dst && len > 0)
    {
        for(x = 0; x < len; x++)
        {
            switch(src[x])
            {
            case STX: case ETB: case DLE: case CR:
                dst[x + offset] = DLE;
                offset++;
                break;
            }

            dst[x + offset] = src[x];
        }
    }

    return x + offset;
}

dword memcpy_unstuff(byte * dst, byte *  src, dword len)
{
    dword x = 0, offset = 0;

    if(src && dst && len > 0)
    {
        for(x = 0; x < len; x++)
        {
            if(src[x] == DLE)
            {
                offset++;
            }
            else
            {
                dst[x - offset] = src[x];
            }
        }
    }

    return x - offset;
}

byte xspAddCRC8(byte  * message, dword length, byte crc)
{
    dword i, j;
    word poly = 0x131;

    for (i = 0; i < length; i++)
    {
        crc = crc ^ message[i];
        for(j = 1; j <= 7; j++)
            if(crc & 128)
                crc = ((crc & 0x7f) * 2) ^ (poly & 0xff);
            else
                crc = ((crc & 0x7f) * 2);
    }

    return crc;
}

byte xspAddCRC8_2(byte  * message, dword length, byte crc)
{
    dword i, j;
    word poly = 0x31;

    for (i = 0; i < length; i++)
    {
        crc = crc ^ message[i];
        for(j = 1; j <= 7; j++)
            if(crc & 128)
                crc = ((crc & 0x7f) * 2) ^ (poly & 0xff);
            else
                crc = ((crc & 0x7f) * 2);
    }

    return crc;
}
"""


def build(*, verbose: bool = True) -> None:
    ffi.set_source("_xenics_serial", csource)
    ffi.compile(verbose=verbose, tmpdir=str(HERE))


if __name__ == "__main__":
    build(verbose=True)
