#!/usr/bin/env python3
"""Build the modded PsoV3.dol and put it into a copy of the game's disc image.

The game executable is the file PsoV3.dol in the disc's file system (the boot
DOL is only a loader). A new DOL that fits in the old file's space replaces it
there. A larger one goes into unused space on the disc, and the file system
entry is pointed at it. Nothing else moves and the image keeps its size. The
input image is not modified.

Adding code moves functions inside the DOL. The movie player, movie.rel, is a
separate module on the disc that calls into the DOL by address, so its
addresses are rewritten to match. Without that, movies hang on a black screen.
This needs the original disc as input and the .elf beside the DOL.

Usage:

    python3 utils/insert_dol.py GAME.iso

This builds the DOL and writes PSO_cstick_mod.iso next to GAME.iso, replacing
any earlier one. Use -o to write elsewhere, or -i OTHER.dol to insert an
existing DOL without building.
"""

import argparse
import bisect
import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import BinaryIO, NamedTuple

REPO_ROOT = Path(__file__).resolve().parent.parent
# Built on its own: plain `ninja` also compares the DOL with the original
# game's checksum, which any mod fails.
DOL_TARGET = "build/GPOE8P/psov3.dol"
DEFAULT_OUTPUT_NAME = "PSO_cstick_mod.iso"
TARGET_NAME = "PsoV3.dol"
MODULE_NAME = "movie.rel"
SYMBOLS_PATH = REPO_ROOT / "config/GPOE8P/psov3/symbols.txt"
CHECKSUM_PATH = REPO_ROOT / "config/GPOE8P/psov3/build.sha1"
NM_PATH = REPO_ROOT / "build/binutils/powerpc-eabi-nm"
DTK_PATH = REPO_ROOT / "build/tools/dtk"

# REL relocation types that carry no address.
R_DOLPHIN_NOP, R_DOLPHIN_SECTION, R_DOLPHIN_END = 201, 202, 203

GAME_ID = b"GPOE8P"
DISC_MAGIC_OFFSET = 0x1C
DISC_MAGIC = 0xC2339F3D
FST_POINTER_OFFSET = 0x424  # u32 FST offset, then u32 FST size
FST_ENTRY_SIZE = 12
RELOCATION_ALIGNMENT = 0x8000


class DiscFile(NamedTuple):
    name: str
    offset: int
    size: int
    entry_offset: int  # where this file's FST entry sits in the image

    @property
    def end(self) -> int:
        return self.offset + self.size


class InsertError(Exception):
    pass


def read_files(image: BinaryIO) -> list[DiscFile]:
    """Return every file listed in the disc's file system table (FST)."""
    header = image.read(0x20)
    magic = header[DISC_MAGIC_OFFSET : DISC_MAGIC_OFFSET + 4]
    if header[:6] != GAME_ID or magic != struct.pack(">I", DISC_MAGIC):
        raise InsertError(f"not a raw {GAME_ID.decode()} disc image (.iso/.gcm)")

    image.seek(FST_POINTER_OFFSET)
    fst_offset, fst_size = struct.unpack(">II", image.read(8))
    image.seek(fst_offset)
    fst = image.read(fst_size)

    # The root entry's last field is the entry count; names follow the entries.
    entry_count = struct.unpack_from(">I", fst, 8)[0]
    names_start = entry_count * FST_ENTRY_SIZE

    files = []
    for index in range(1, entry_count):
        position = index * FST_ENTRY_SIZE
        flags_and_name, offset, size = struct.unpack_from(">III", fst, position)
        is_directory = flags_and_name >> 24
        if is_directory:
            continue
        name_start = names_start + (flags_and_name & 0xFFFFFF)
        name = fst[name_start : fst.index(b"\0", name_start)].decode("ascii", "replace")
        files.append(DiscFile(name, offset, size, fst_offset + position))
    return files


def find_free_offset(files: list[DiscFile], image_size: int, length: int) -> int:
    """Return an aligned offset in the largest gap between files that holds length bytes."""
    ordered = sorted(files, key=lambda file: file.offset)

    gaps = []
    used_end = ordered[0].end
    for file in ordered[1:]:
        gaps.append((used_end, file.offset))
        used_end = max(used_end, file.end)
    gaps.append((used_end, image_size))

    fitting = []
    for start, end in gaps:
        aligned = (start + RELOCATION_ALIGNMENT - 1) & ~(RELOCATION_ALIGNMENT - 1)
        if end - aligned >= length:
            fitting.append((end - aligned, aligned))
    if not fitting:
        raise InsertError(f"no unused space on the disc can hold {length:,} bytes")
    return max(fitting)[1]


def original_symbols() -> dict[str, tuple[int, int]]:
    """Return the original DOL's uniquely named symbols: name -> (address, size)."""
    pattern = re.compile(r"^(\S+) = [^:]+:0x([0-9A-F]+);.*?size:0x([0-9A-F]+)")
    matches = [m for line in SYMBOLS_PATH.read_text().splitlines() if (m := pattern.match(line))]
    names = Counter(m[1] for m in matches)
    return {m[1]: (int(m[2], 16), int(m[3], 16)) for m in matches if names[m[1]] == 1}


def built_symbols(elf: Path) -> dict[str, int]:
    """Return the built DOL's uniquely named symbols: name -> address."""
    listing = subprocess.run([NM_PATH, elf], capture_output=True, text=True, check=True)
    rows = [fields for line in listing.stdout.splitlines() if len(fields := line.split()) == 3]
    names = Counter(row[2] for row in rows)
    return {name: int(address, 16) for address, _, name in rows if names[name] == 1}


def relink_module(module: bytes, elf: Path) -> tuple[bytes, int]:
    """Point the module's DOL addresses at elf's layout. Return it and the change count."""
    old = original_symbols()
    new = built_symbols(elf)
    by_address = sorted((address, size, name) for name, (address, size) in old.items())
    starts = [address for address, _, _ in by_address]

    def moved(address: int) -> int:
        index = bisect.bisect_right(starts, address) - 1
        start, size, name = by_address[max(index, 0)]
        if not start <= address < start + max(size, 1) or name not in new:
            raise InsertError(f"{MODULE_NAME} uses 0x{address:x}, which has no known new address")
        return new[name] + (address - start)

    patched = bytearray(module)
    changed = 0
    table_offset, table_size = struct.unpack_from(">II", module, 0x28)
    for entry in range(table_offset, table_offset + table_size, 8):
        module_id, position = struct.unpack_from(">II", module, entry)
        if module_id != 0:  # Only module 0, the DOL, is addressed absolutely.
            continue
        while module[position + 2] != R_DOLPHIN_END:
            if module[position + 2] not in (R_DOLPHIN_NOP, R_DOLPHIN_SECTION):
                address = struct.unpack_from(">I", module, position + 4)[0]
                target = moved(address)
                changed += target != address
                struct.pack_into(">I", patched, position + 4, target)
            position += 8
    return bytes(patched), changed


def is_original_dol(dol: bytes) -> bool:
    return hashlib.sha1(dol).hexdigest() == CHECKSUM_PATH.read_text().split()[0]


def check_elf_matches(elf: Path, dol: bytes) -> None:
    """Refuse an .elf from another build: its addresses would corrupt movie.rel."""
    with tempfile.TemporaryDirectory() as directory:
        converted = Path(directory) / "from_elf.dol"
        subprocess.run([DTK_PATH, "elf2dol", elf, converted], capture_output=True, check=True)
        if converted.read_bytes() != dol:
            raise InsertError(f"{elf} is not the build that produced this DOL")


def insert_dol(source: Path, output: Path, dol: bytes, elf: Path) -> str:
    """Write output as a copy of source holding dol. Return a description of the change."""
    with source.open("rb") as image:
        files = read_files(image)

    target = next((file for file in files if file.name == TARGET_NAME), None)
    if target is None:
        raise InsertError(f"the disc has no {TARGET_NAME}")
    # movie.rel is relinked from the original addresses, so a modded disc would be shifted twice.
    with source.open("rb") as image:
        image.seek(target.offset)
        if not is_original_dol(image.read(target.size)):
            raise InsertError(f"{source} is already modified; use the original disc image")

    # Relink before writing anything, so a failure leaves no half-made image.
    module_file = module = None
    changed = 0
    if not is_original_dol(dol):
        module_file = next((file for file in files if file.name == MODULE_NAME), None)
        if module_file is None:
            raise InsertError(f"the disc has no {MODULE_NAME}")
        if not elf.is_file():
            raise InsertError(f"{elf} is needed to relink {MODULE_NAME}")
        check_elf_matches(elf, dol)
        with source.open("rb") as image:
            image.seek(module_file.offset)
            module, changed = relink_module(image.read(module_file.size), elf)

    if len(dol) <= target.size:
        offset = target.offset
        placement = "replaced in place"
    else:
        offset = find_free_offset(files, source.stat().st_size, len(dol))
        placement = "moved to unused space"

    # Written under a temporary name and renamed once verified, so a failed or
    # interrupted run never leaves a broken image under the output's name.
    partial = output.with_name(output.name + ".partial")
    try:
        shutil.copyfile(source, partial)
        with partial.open("r+b") as image:
            image.seek(offset)
            image.write(dol)
            # Skip the entry's flags and name; rewrite its file offset and size.
            image.seek(target.entry_offset + 4)
            image.write(struct.pack(">II", offset, len(dol)))
            if module is not None:
                image.seek(module_file.offset)
                image.write(module)
        verify(partial, dol)
        partial.replace(output)
    finally:
        partial.unlink(missing_ok=True)
    return (
        f"{TARGET_NAME} {placement}: offset 0x{offset:x}, {target.size:,} -> {len(dol):,} bytes"
        f"\n{MODULE_NAME}: {changed} addresses updated"
    )


def verify(output: Path, dol: bytes) -> None:
    """Read the DOL back through the file system and check it matches."""
    with output.open("rb") as image:
        target = next(file for file in read_files(image) if file.name == TARGET_NAME)
        image.seek(target.offset)
        if image.read(target.size) != dol:
            raise InsertError(f"{output} failed verification")


def build_dol() -> Path:
    """Bring the DOL up to date with the source and return its path."""
    if subprocess.run(["ninja", DOL_TARGET], cwd=REPO_ROOT).returncode != 0:
        raise InsertError("the build failed; no image was written")
    return REPO_ROOT / DOL_TARGET


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("iso", type=Path, help="original disc image (not modified)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help=f"disc image to write (default: {DEFAULT_OUTPUT_NAME} next to the input)",
    )
    parser.add_argument("-i", "--dol", type=Path, help="insert this DOL instead of building one")
    args = parser.parse_args()
    output = args.output or args.iso.with_name(DEFAULT_OUTPUT_NAME)

    try:
        # Checked before building, so a mistyped path fails at once.
        if not args.iso.is_file():
            raise InsertError(f"no such disc image: {args.iso}")
        if output.exists() and output.samefile(args.iso):
            raise InsertError("the output must not be the input image")
        dol = args.dol or build_dol()
        summary = insert_dol(args.iso, output, dol.read_bytes(), dol.with_suffix(".elf"))
    except (InsertError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(summary)
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
