# Tiny stand-in for the simple_parsing package: nfc_initialize only uses field() to declare its Args dataclass.
import dataclasses


def field(default=dataclasses.MISSING, alias=None, **_):
    return dataclasses.field(default=default)
