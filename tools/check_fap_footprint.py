#!/usr/bin/env python3
"""Fail when a .fap cannot launch on Momentum, or claims the wrong contract.

Three independent launch gates are checked:

1. Section footprint. The loader asks for one contiguous block of
   (section size + 1024) for every SHF_ALLOC section and fails the launch with
   "Out of Memory" when the largest free block is smaller
   (lib/flipper_application/elf/elf_file.c). The largest section is the real
   gate, not the file size on disk.

2. Linked protocol code. The firmware exports subghz_protocol_registry, so no
   protocol object may be defined in the fap; if one is, libsubghz.a got linked
   again and every decoder and encoder comes with it.

3. Manifest. The app must be built for API 87.1 or newer / target 7 and ask for
   at most 4 KiB of stack; 8 KiB was the original value and left too little of
   the FAP heap for the app's own view models.

FAPs are relocatable ELFs whose only allocatable sections are .text, .rodata,
.data and .bss (targets/f7/application_ext.ld), so those are what we measure.
"""

import re
import struct
import subprocess
import sys

# Measured, alloc total = text + rodata. OFW compiles a little larger than
# Momentum for the same source, so each SDK gets its own budget; every limit is
# the measurement plus 4 percent, rounded down. Unknown APIs get the looser one.
PROFILES = {
    (87, 1): (16_673, 16_451, 33_125),  # text 16_032, rodata 15_819, alloc 31_851
}
FALLBACK = (19_044, 16_909, 35_953)  # OFW 88.5: text 18_312, rodata 16_259, alloc 34_571
STACK_LIMIT = 4_096
API_MINOR = 1
API_MAJOR = 87
HW_TARGET = 7
FAP_MANIFEST_MAGIC = 0x52474448
GAUGED = (".text", ".rodata", ".data", ".bss")

ROW = re.compile(
    r"^\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+\S+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s"
)


def section_table(path):
    out = subprocess.run(
        ["readelf", "-S", "-W", path], capture_output=True, text=True, check=True
    ).stdout
    sections = {}
    for line in out.splitlines():
        match = ROW.match(line)
        if match:
            sections[match.group(1)] = (int(match.group(2), 16), int(match.group(3), 16))
    return sections


def linked_protocol_symbols(path):
    out = subprocess.run(
        ["readelf", "-s", "-W", path], capture_output=True, text=True, check=True
    ).stdout
    hits = []
    for line in out.splitlines():
        fields = line.split()
        if len(fields) < 8:
            continue
        name = fields[7]
        if fields[6] == "UND":
            continue
        if re.search(r"subghz_protocol_(encoder|decoder)_", name):
            hits.append(name)
    return hits


def main(path):
    sections = section_table(path)
    failures = []

    meta = sections.get(".fapmeta")
    manifest = None
    if meta is None or meta[1] < 16:
        failures.append(".fapmeta: missing or short")
    else:
        with open(path, "rb") as fap:
            fap.seek(meta[0])
            manifest = struct.unpack("<IIHHHH", fap.read(16))

    if manifest is None:
        text_limit, rodata_limit, total_limit = FALLBACK
        print(f"ok   .fapmeta: unreadable, using fallback budget {FALLBACK}")
    else:
        magic, _version, api_minor, api_major, target, stack = manifest
        text_limit, rodata_limit, total_limit = PROFILES.get(
            (api_major, api_minor), FALLBACK
        )
        if magic != FAP_MANIFEST_MAGIC:
            failures.append(f".fapmeta: bad magic 0x{magic:08x}")
        elif target != HW_TARGET:
            failures.append(f".fapmeta: target {target}, want {HW_TARGET}")
        elif (api_major, api_minor) < (API_MAJOR, API_MINOR):
            failures.append(
                f".fapmeta: api {api_major}.{api_minor}, want >= {API_MAJOR}.{API_MINOR}"
            )
        elif stack > STACK_LIMIT:
            failures.append(f".fapmeta: stack {stack} > {STACK_LIMIT}")
        else:
            print(
                f"ok   .fapmeta: api {api_major}.{api_minor}, target {target}, "
                f"stack {stack}, budget {text_limit}/{rodata_limit}/{total_limit}"
            )

    for name, limit in ((".text", text_limit), (".rodata", rodata_limit)):
        entry = sections.get(name)
        if entry is None:
            failures.append(f"{name}: missing")
        elif entry[1] > limit:
            failures.append(f"{name}: {entry[1]} > {limit} bytes before the +1024 loader margin")
        else:
            print(f"ok   {name}: {entry[1]} <= {limit}")

    total = sum(sections.get(name, (0, 0))[1] for name in GAUGED)
    if total > total_limit:
        failures.append(f"alloc total: {total} > {total_limit}")
    else:
        print(f"ok   alloc total: {total} <= {total_limit}")

    linked = linked_protocol_symbols(path)
    if linked:
        failures.append(f"protocol code linked: {len(linked)} symbols, first {linked[0]}")
    else:
        print("ok   no protocol code linked")

    if failures:
        print(f"FAIL {path}")
        for failure in failures:
            print(f"  {failure}")
        return 1

    print(f"PASS {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
