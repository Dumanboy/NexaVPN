#!/usr/bin/env python3
"""Repackage sing-box's gomobile -libname=box AAR for the isolated bg namespace.

This AAR names its native library libbox.so (not libgojni.so). Its generated Java
runtime classes are already moved to bg.* by the existing repackage helper, but the
JNI exports in libbox.so must also be renamed from Java_go_* to Java_bg_*.
The current ELF uses DT_GNU_HASH only, so that table is rebuilt in place and verified.
"""
from __future__ import annotations

import io
import re
import struct
import sys
import zipfile
from pathlib import Path

DT_NULL = 0
DT_HASH = 4
DT_STRTAB = 5
DT_SYMTAB = 6
DT_SYMENT = 11
DT_GNU_HASH = 0x6FFFFEF5
PT_DYNAMIC = 2


def parse_elf(data: bytes):
    if data[:4] != b"\x7fELF" or data[5] != 1:
        raise ValueError("only little-endian ELF files are supported")
    elf_class = data[4]
    if elf_class not in (1, 2):
        raise ValueError("unsupported ELF class")
    is64 = elf_class == 2
    raw = bytearray(data)

    if is64:
        phoff = struct.unpack_from("<Q", raw, 0x20)[0]
        shoff = struct.unpack_from("<Q", raw, 0x28)[0]
        phentsize, phnum = struct.unpack_from("<HH", raw, 0x36)
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", raw, 0x3A)
        phfmt, shfmt = "<IIQQQQQQ", "<IIQQQQIIQQ"
    else:
        phoff = struct.unpack_from("<I", raw, 0x1C)[0]
        shoff = struct.unpack_from("<I", raw, 0x20)[0]
        phentsize, phnum = struct.unpack_from("<HH", raw, 0x2A)
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", raw, 0x2E)
        phfmt, shfmt = "<IIIIIIII", "<IIIIIIIIII"

    dynamic = None
    for i in range(phnum):
        off = phoff + i * phentsize
        vals = struct.unpack_from(phfmt, raw, off)
        if is64:
            p_type, p_offset, p_filesz = vals[0], vals[2], vals[5]
        else:
            p_type, p_offset, p_filesz = vals[0], vals[1], vals[4]
        if p_type == PT_DYNAMIC:
            dynamic = (p_offset, p_filesz)

    if dynamic is None:
        raise ValueError("ELF has no PT_DYNAMIC segment")
    dynoff, dynsize = dynamic
    dynfmt, dynstep = ("<qQ", 16) if is64 else ("<iI", 8)
    tags = {}
    for cursor in range(dynoff, dynoff + dynsize, dynstep):
        tag, value = struct.unpack_from(dynfmt, raw, cursor)
        if tag == DT_NULL:
            break
        tags.setdefault(tag, value)
    else:
        raise ValueError("PT_DYNAMIC has no DT_NULL terminator")

    if DT_GNU_HASH not in tags or DT_SYMTAB not in tags or DT_STRTAB not in tags:
        raise ValueError("required GNU hash or dynamic symbol table tags are missing")
    if DT_HASH in tags:
        raise ValueError("unexpected DT_HASH: update this patcher to rebuild both hash tables")
    syment = tags.get(DT_SYMENT, 24 if is64 else 16)

    if not shoff or not shnum or shstrndx >= shnum:
        raise ValueError("section headers are required for a safe in-place GNU hash update")
    sections = []
    for i in range(shnum):
        off = shoff + i * shentsize
        values = struct.unpack_from(shfmt, raw, off)
        sections.append({
            "name": values[0], "type": values[1], "addr": values[3],
            "offset": values[4], "size": values[5], "entsize": values[9],
            "header_off": off,
        })
    shstr = sections[shstrndx]
    shstrdata = raw[shstr["offset"]:shstr["offset"] + shstr["size"]]

    def section_name(section):
        start = section["name"]
        if start >= len(shstrdata):
            raise ValueError("section name offset is outside .shstrtab")
        end = shstrdata.find(b"\0", start)
        if end < 0:
            raise ValueError("unterminated section name")
        return bytes(shstrdata[start:end]).decode("ascii", "replace")

    by_name = {section_name(section): section for section in sections}
    for name in (".dynsym", ".dynstr", ".gnu.hash"):
        if name not in by_name:
            raise ValueError(f"missing {name} section")
    dynsym, dynstr, gnu = (by_name[".dynsym"], by_name[".dynstr"], by_name[".gnu.hash"])
    if dynsym["addr"] != tags[DT_SYMTAB] or dynstr["addr"] != tags[DT_STRTAB] or gnu["addr"] != tags[DT_GNU_HASH]:
        raise ValueError("dynamic tags do not match the corresponding ELF sections")
    if not syment or dynsym["size"] % syment:
        raise ValueError("invalid .dynsym entry size")
    nchain = dynsym["size"] // syment
    return raw, is64, syment, nchain, dynsym, dynstr, gnu


def elf_gnu_hash(name: bytes) -> int:
    value = 5381
    for byte in name:
        value = ((value << 5) + value + byte) & 0xFFFFFFFF
    return value


def rebuild_gnu_hash(data: bytes, required_symbols: list[bytes]):
    raw, is64, syment, nchain, dynsym, dynstr, gnu = parse_elf(data)
    word_size = 8 if is64 else 4
    bloom_bits = word_size * 8
    symtab_off, strtab_off, strtab_size = dynsym["offset"], dynstr["offset"], dynstr["size"]

    def symbol_name(index):
        name_offset = struct.unpack_from("<I", raw, symtab_off + index * syment)[0]
        if name_offset >= strtab_size:
            raise ValueError("dynamic symbol name is outside .dynstr")
        start = strtab_off + name_offset
        end = raw.find(b"\0", start, strtab_off + strtab_size)
        if end < 0:
            raise ValueError("unterminated dynamic symbol name")
        return bytes(raw[start:end])

    # Keep the original first-hashed symbol and bloom shift: earlier symbols may be local.
    old_bucket_count, symoffset, old_bloom_size, bloom_shift = struct.unpack_from("<IIII", raw, gnu["offset"])
    if not (1 <= symoffset < nchain):
        raise ValueError(f"invalid GNU hash symoffset: {symoffset}/{nchain}")

    # One bucket is valid without reordering .dynsym, which would break relocations.
    bucket_count = 1
    bloom_size = 1
    bloom_word = 0
    chain_hashes = []
    for index in range(symoffset, nchain):
        info_offset = symtab_off + index * syment + (4 if is64 else 12)
        binding = raw[info_offset] >> 4
        if binding == 0:
            raise ValueError(f"local dynamic symbol appears after symoffset at index {index}")
        value = elf_gnu_hash(symbol_name(index))
        chain_hashes.append(value & ~1)
        bloom_word |= (1 << (value % bloom_bits)) | (1 << ((value >> bloom_shift) % bloom_bits))

    buckets = [symoffset if chain_hashes else 0]
    if chain_hashes:
        chain_hashes[-1] |= 1
    word_fmt = "<Q" if is64 else "<I"
    table = bytearray(struct.pack("<IIII", bucket_count, symoffset, bloom_size, bloom_shift))
    table += struct.pack(word_fmt, bloom_word)
    table += struct.pack("<I", *buckets)
    if chain_hashes:
        table += struct.pack(f"<{len(chain_hashes)}I", *chain_hashes)
    if len(table) > gnu["size"]:
        raise ValueError(f"new GNU hash table ({len(table)} bytes) exceeds reserved section ({gnu['size']} bytes)")

    hash_off = gnu["offset"]
    raw[hash_off:hash_off + gnu["size"]] = b"\0" * gnu["size"]
    raw[hash_off:hash_off + len(table)] = table
    if is64:
        struct.pack_into("<Q", raw, gnu["header_off"] + 32, len(table))
    else:
        struct.pack_into("<I", raw, gnu["header_off"] + 20, len(table))

    # Verify lookup using the GNU dynamic-linker hash traversal.
    def lookup(query):
        value = elf_gnu_hash(query)
        bloom_off = hash_off + 16
        bloom = struct.unpack_from(word_fmt, raw, bloom_off)[0]
        mask = (1 << (value % bloom_bits)) | (1 << ((value >> bloom_shift) % bloom_bits))
        if bloom & mask != mask:
            return False
        bucket_off = bloom_off + word_size * bloom_size
        chain_off = bucket_off + 4 * bucket_count
        index = struct.unpack_from("<I", raw, bucket_off + (value % bucket_count) * 4)[0]
        while index:
            chain = struct.unpack_from("<I", raw, chain_off + 4 * (index - symoffset))[0]
            if (chain & ~1) == (value & ~1) and symbol_name(index) == query:
                return True
            if chain & 1:
                break
            index += 1
        return False

    for name in required_symbols:
        if not lookup(name):
            raise ValueError(f"GNU hash lookup failed for {name.decode('ascii')}")
        old_name = name.replace(b"Java_bg_", b"Java_go_", 1)
        if lookup(old_name):
            raise ValueError(f"old JNI symbol remains resolvable: {old_name.decode('ascii')}")
    return bytes(raw), len(table), nchain


def patch_native_library(data: bytes):
    symbols = sorted(set(re.findall(rb"Java_go_(?:Seq|Universe)_[A-Za-z0-9_]+", data)))
    if not symbols:
        raise ValueError("no Java_go_Seq/Universe JNI exports found in libbox.so")
    patched = data
    renamed = []
    for old in symbols:
        new = old.replace(b"Java_go_", b"Java_bg_", 1)
        if len(old) != len(new):
            raise ValueError("JNI symbol substitution changed string length")
        patched = patched.replace(old, new)
        renamed.append(new)
    patched = patched.replace(b"go/Seq", b"bg/Seq").replace(b"go/Universe", b"bg/Universe")
    patched, table_size, symbol_count = rebuild_gnu_hash(patched, renamed)
    if b"Java_go_Seq_" in patched or b"Java_go_Universe_" in patched:
        raise ValueError("old JNI export names remain in libbox.so")
    return patched, renamed, table_size, symbol_count


def patch_classes_jar(data: bytes):
    source = zipfile.ZipFile(io.BytesIO(data))
    output = io.BytesIO()
    substitutions = ((b"go/Seq", b"bg/Seq"), (b"go/Universe", b"bg/Universe"), (b"go/error", b"bg/error"))
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            name = item.filename
            payload = source.read(item.filename)
            if name.endswith(".class"):
                for old, new in substitutions:
                    payload = payload.replace(old, new)
            if name.startswith("go/"):
                name = "bg/" + name[3:]
            target.writestr(name, payload)
    return output.getvalue()


def main(input_path: str):
    source_path = Path(input_path)
    if not source_path.is_file() or source_path.suffix.lower() != ".aar":
        raise SystemExit("usage: repackage-libbox-aar.py INPUT.aar")
    output_path = source_path.with_name(source_path.stem + "-bg.aar")

    with zipfile.ZipFile(source_path) as source:
        files = {item.filename: source.read(item.filename) for item in source.infolist() if not item.is_dir()}
    if "classes.jar" not in files:
        raise SystemExit("AAR is missing classes.jar")
    files["classes.jar"] = patch_classes_jar(files["classes.jar"])

    reports = []
    for name in sorted(files):
        if name.startswith("jni/") and name.endswith("/libbox.so"):
            patched, renamed, table_size, count = patch_native_library(files[name])
            files[name] = patched
            reports.append((name, len(renamed), table_size, count))
    if not reports:
        raise SystemExit("AAR contains no jni/<abi>/libbox.so")

    available_abis = {name.split("/")[1] for name in files if name.startswith("jni/") and name.endswith("/libbox.so")}
    for abi in ("arm64-v8a", "armeabi-v7a"):
        if abi not in available_abis:
            raise SystemExit(f"AAR is missing required ABI {abi}")

    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for name, payload in files.items():
            target.writestr(name, payload)
    temporary.replace(output_path)

    with zipfile.ZipFile(output_path) as check:
        classes = zipfile.ZipFile(io.BytesIO(check.read("classes.jar")))
        class_names = classes.namelist()
        if "bg/Seq.class" not in class_names or "bg/Universe.class" not in class_names:
            raise SystemExit("bg.Seq/bg.Universe classes are missing after repackaging")
        if any(name.startswith("go/") for name in class_names):
            raise SystemExit("old go.* Java runtime classes remain")
        seq_class = classes.read("bg/Seq.class")
        if b"loadLibrary" not in seq_class or b"box" not in seq_class:
            raise SystemExit('bg.Seq no longer loads libbox.so')
        for abi in available_abis:
            native = check.read(f"jni/{abi}/libbox.so")
            if b"Java_go_Seq_init" in native or b"Java_bg_Seq_init" not in native:
                raise SystemExit(f"JNI symbol verification failed for {abi}")

    print(f"LIBBOX_BG_PATCH_OK: {output_path}")
    for name, renamed, table_size, count in reports:
        print(f"{name}: {renamed} JNI exports renamed; GNU hash rebuilt ({table_size} bytes, {count} dynamic symbols)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
