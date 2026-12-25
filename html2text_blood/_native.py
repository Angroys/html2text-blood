"""The Blood library behind this package, and the byte streams that it and Python exchange.

A stream is a row of items: a length of four bytes and as many bytes of UTF-8, or 0xFFFFFFFF for None.
"""

import ctypes
import os
import sys
from ctypes import c_longlong, c_size_t, c_ulonglong, c_void_p, py_object, pythonapi
from struct import Struct

_SUFFIX = {"darwin": "dylib", "win32": "dll"}.get(sys.platform, "so")
_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_core." + _SUFFIX)
try:
    _lib = ctypes.PyDLL(_PATH)
except OSError as err:
    raise ImportError("html2text-blood has no library for this system: run build.sh first (%s)" % err) from err

SEED = int.from_bytes(os.urandom(8), "little")
limit = getattr(sys, "get_int_max_str_digits", int)
_u32 = Struct("<I")
_NONE = b"\xff\xff\xff\xff"


# Grows with each change of config and of the tables, so that the converters notice it.
changes = [0]


class Table(dict):
    """A dict that notes when it is changed."""


def _noting(name):
    f = getattr(dict, name)

    def method(self, *args, **kw):
        changes[0] += 1
        return f(self, *args, **kw)

    method.__name__ = name
    return method


for _name in ("__setitem__", "__delitem__", "__ior__", "clear", "pop", "popitem", "setdefault", "update"):
    setattr(Table, _name, _noting(_name))


class Failed(Exception):
    """What the library raises; the caller turns it into the exception that html2text raises."""


# ---- streams ----


def dump_text(s):
    if s is None:
        return _NONE
    b = s.encode("utf-8", "surrogatepass")
    return _u32.pack(len(b)) + b


def dump_int(n):
    b = b"%d" % n
    return _u32.pack(len(b)) + b


def dump_dict(d):
    pack = _u32.pack
    n = b"%d" % len(d)
    out = [pack(len(n)), n]
    for k, v in d.items():
        k = k.encode("utf-8", "surrogatepass")
        if v is None:
            out += pack(len(k)), k, _NONE
        else:
            v = v.encode("utf-8", "surrogatepass")
            out += pack(len(k)), k, pack(len(v)), v
    return b"".join(out)


def dump_sheet(d):
    return dump_int(len(d)) + b"".join([dump_text(k) + dump_dict(v) for k, v in d.items()])


def items(b):
    """The items of a stream, one after the other."""
    out = []
    p, end, size = 0, len(b), _u32.unpack_from
    while p < end:
        (n,) = size(b, p)
        p += 4
        if n == 0xFFFFFFFF:
            out.append(None)
        else:
            out.append(b[p : p + n].decode("utf-8", "surrogatepass"))
            p += n
    return iter(out)


def read_dict(it):
    n = next(it)
    return {} if n == "0" else {next(it): next(it) for _ in range(int(n))}


def read_sheet(it):
    out = {}
    for _ in range(int(next(it))):
        k = next(it)
        out[k] = read_dict(it)
    return out


# ---- calls ----


class _Fns(ctypes.Structure):
    _fields_ = [(n, c_ulonglong) for n in ("text", "bytes", "int", "raise_", "call", "kind", "errors")]


def _address(f):
    return ctypes.cast(f, c_void_p).value


CALLBACK = ctypes.PYFUNCTYPE(c_longlong, py_object, c_longlong, c_longlong, c_longlong, c_void_p, c_size_t)
_errors = ctypes.c_char_p(b"surrogatepass")


def functions(callback):
    """The addresses that the library gets. The caller has to keep the result."""
    f = _Fns(
        _address(pythonapi.PyUnicode_DecodeUTF8), _address(pythonapi.PyBytes_FromStringAndSize),
        _address(pythonapi.PyLong_FromLongLong), _address(pythonapi.PyErr_SetNone),
        _address(callback) if callback else 0, id(Failed), _address(_errors),
    )
    f.keep = callback
    return f


new = _lib.h2t_new
new.argtypes, new.restype = [c_void_p, c_ulonglong], c_ulonglong
free = _lib.h2t_free
free.argtypes, free.restype = [c_ulonglong], None
op = _lib.h2t_op
op.argtypes = [c_ulonglong, py_object, c_ulonglong, c_longlong, c_longlong, ctypes.c_char_p, c_size_t]
op.restype = py_object
_util = _lib.h2t_util
_util.argtypes = [c_void_p, c_ulonglong, c_longlong, c_ulonglong, ctypes.c_char_p, c_size_t, c_void_p]
_util.restype = py_object
_fns = functions(None)
_fns_at = ctypes.addressof(_fns)


def failure(code, what=b"", width=0, seen=limit):
    """The exception that html2text raises in the case that the library calls `code`."""
    if code in (2, 3):
        try:
            int(what.decode("utf-8", "surrogatepass"), 16 if code == 3 else 10)
        except ValueError as err:
            return err
    if code == 4:
        from urllib.parse import urljoin

        try:
            urljoin(*items(what))
        except ValueError as err:
            return err
    if code == 7:
        return ValueError("invalid width %r (must be > 0)" % (width,))
    if code == 11:
        return KeyError(what.decode())
    if code == 14:
        return ValueError(
            "Exceeds the limit (%d digits) for integer string conversion; "
            "use sys.set_int_max_str_digits() to increase the limit" % seen()
        )
    kinds = {
        5: (AssertionError,), 6: (IndexError, "list index out of range"), 8: (ZeroDivisionError, "division by zero"),
        9: (MemoryError,), 10: (TypeError, "an option that must be a string is not one"),
        12: (RuntimeError, "the parser is already running"), 13: (IndexError, "string index out of range"),
        15: (RuntimeError, "the converter was used from elsewhere while one of its methods ran"),
    }
    kind, *args = kinds.get(code, (RuntimeError, "html2text-blood failed (code %d)" % code))
    return kind(*args)


def util(what, x, data):
    """Runs one of the functions of functions.blood."""
    code = c_ulonglong()
    try:
        return _util(_fns_at, what, x, SEED, data, len(data), ctypes.addressof(code))
    except Failed:
        pass
    raise failure(code.value)
