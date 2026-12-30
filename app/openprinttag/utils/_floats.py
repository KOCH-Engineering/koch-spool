# KOCH Spool: stand-in for the two numpy calls fields.py needs (round a number to half / single precision),
# so the app does not need numpy (tens of MB on a Raspberry Pi) just for this.
import struct


def float16(x):
    return struct.unpack("<e", struct.pack("<e", float(x)))[0]


def float32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]
