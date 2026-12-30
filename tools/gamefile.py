"""Reads your copy of the game (a decrypted .cci or .3ds file) and takes out the files the mod is made from. The game file is only read."""

import hashlib
import os
import shutil
import struct

import paths
from kpr import lz11

TITLE = 0x0004000000183600  # Kirby: Planet Robobot
PROGRAM_SHA256 = "c53ab005b4d6a6e035676c760b4cab29282c15bf93c6550fe403885608a976dd"  # the program the patch was made for
UNIT = 0x200  # sizes and places in the headers are counted in blocks of 512 bytes
SCRIPTS = "mint/Etc.bin.cmp"  # menu scripts, also needed unpacked


class Problem(Exception):
    """Something the person at the keyboard can solve: shown as a plain message."""


def u32(data, at):
    return struct.unpack_from("<I", data, at)[0]


class Game:
    """files: {name: (place, size)}; read(name) and program() return the contents."""

    def __init__(self, path):
        self.file = open(path, "rb")
        self.size = os.path.getsize(path)
        if self.size < 0x200:
            raise Problem("This is not a .cci or .3ds file of a 3DS game:\n  %s" % path)
        head = self.at(0, 0x200)
        if head[0x100:0x104] == b"NCSD":
            self.start = u32(head, 0x120) * UNIT
        elif head[0x100:0x104] == b"NCCH":
            self.start = 0
        elif head[:4] == b"Z3DS":
            raise Problem(
                'This is a compressed game file (.zcci or .zcxi). In Azahar, choose Tools, "Decompress ROM File...",\nand use the new file.'
            )
        else:
            raise Problem("This is not a .cci or .3ds file of a 3DS game:\n  %s" % path)
        self.head = self.at(self.start, 0x200)
        if self.head[0x100:0x104] != b"NCCH":
            raise Problem("The game file is damaged (its first part has no header).")
        title = struct.unpack_from("<Q", self.head, 0x118)[0]
        if title != TITLE:
            raise Problem(
                "This is another game or version: title ID %016X.\nThe mod needs Kirby: Planet Robobot with title ID %016X."
                % (title, TITLE)
            )
        if self.size < self.start + u32(self.head, 0x104) * UNIT:
            raise Problem("The game file is incomplete: it is smaller than its own header says.")
        table = self.start + u32(self.head, 0x1B0) * UNIT
        if self.at(table, 4) != b"IVFC":
            raise Problem("The game file is encrypted. The kit needs a decrypted copy, like the ones Azahar can play.")
        self.files = {}
        self._tables(table)

    def at(self, place, size):
        self.file.seek(place)
        return self.file.read(size)

    def _tables(self, start):
        head = self.at(start, 0x60)
        block = 1 << u32(head, 0x4C)
        level3 = start + (0x60 + u32(head, 8) + block - 1) // block * block
        q = struct.unpack("<10I", self.at(level3, 40))
        if q[0] != 0x28:
            raise Problem("The game file is damaged (its file table cannot be read).")
        self._folders, self._entries = self.at(level3 + q[3], q[4]), self.at(level3 + q[7], q[8])
        self._data = level3 + q[9]
        self._walk(0, "")

    def _walk(self, folder, prefix):
        end = 0xFFFFFFFF
        _, _, child, entry, _, _ = struct.unpack_from("<6I", self._folders, folder)
        while entry != end:
            _, following, place, size, _, n = struct.unpack_from("<IIQQII", self._entries, entry)
            name = self._entries[entry + 32 : entry + 32 + n].decode("utf-16le")
            self.files[prefix + name] = (place, size)
            entry = following
        while child != end:
            _, following, _, _, _, n = struct.unpack_from("<6I", self._folders, child)
            self._walk(child, prefix + self._folders[child + 24 : child + 24 + n].decode("utf-16le") + "/")
            child = following

    def read(self, name):
        place, size = self.files[name]
        return self.at(self._data + place, size)

    def program(self):
        """the game's program (".code"), unpacked"""
        packed = self.at(self.start + 0x200, 0x800)[0x0D] & 1
        place = self.start + u32(self.head, 0x1A0) * UNIT
        table = self.at(place, 0x200)
        for i in range(10):
            name, at, size = struct.unpack_from("<8sII", table, 16 * i)
            if name.rstrip(b"\0") == b".code":
                data = self.at(place + 0x200 + at, size)
                return unpack_backwards(data) if packed else data
        raise Problem("The game file is damaged (it contains no program).")


def unpack_backwards(data):
    """the compression of 3DS programs: read from the end to the beginning"""
    sizes, more = struct.unpack_from("<II", data, len(data) - 8)
    out = bytearray(data) + bytearray(more)
    r, stop, w = len(data) - (sizes >> 24), len(data) - (sizes & 0xFFFFFF), len(out)
    while r > stop:
        r -= 1
        flags = out[r]
        for _ in range(8):
            if r <= stop:
                break
            if flags & 0x80:
                r -= 2
                pair = out[r] | out[r + 1] << 8
                back = (pair & 0xFFF) + 3
                for _ in range((pair >> 12) + 3):
                    w -= 1
                    out[w] = out[w + back]
            else:
                r -= 1
                w -= 1
                out[w] = out[r]
            flags = flags << 1 & 0xFF
    return bytes(out)


def wanted():
    """the names of the game files the mod is made from"""
    with open(os.path.join(paths.ROOT, "tools", "gamefiles.txt"), encoding="utf-8") as f:
        return f.read().split()


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def take_out(path):
    """fills work/original and work/program.bin; returns the opened game"""
    game = Game(path)
    stamp, note = (
        "%s %d %d" % (os.path.basename(path), os.path.getsize(path), os.stat(path).st_mtime_ns),
        os.path.join(paths.WORK, "taken_out.txt"),
    )
    names = wanted()
    if os.path.exists(note) and open(note, encoding="utf-8").read() == stamp + "\n" + "\n".join(names):
        return game  # the same game file as last time
    program = game.program()
    checksum = hashlib.sha256(program).hexdigest()
    if checksum != PROGRAM_SHA256:
        raise Problem(
            "This is another version of the game: its program is not the one the mod was made for.\n"
            "If your copy already contains a mod or an update, use the original game file.\n(SHA-256 of its program: %s)" % checksum
        )
    missing = [n for n in names if n not in game.files]
    if missing:
        raise Problem("The game file is incomplete: %d files are missing, for example %s" % (len(missing), missing[0]))
    shutil.rmtree(paths.ORIGINAL, ignore_errors=True)
    for n in names:
        write(os.path.join(paths.ORIGINAL, n), game.read(n))
    write(paths.PROGRAM, program)
    write(os.path.join(paths.CACHE, "Etc.bin"), lz11(game.read(SCRIPTS)))
    write(paths.NAMES, "\n".join(sorted(game.files)).encode())
    write(note, (stamp + "\n" + "\n".join(names)).encode())
    return game
