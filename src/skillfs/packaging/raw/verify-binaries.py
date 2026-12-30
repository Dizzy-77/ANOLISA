#!/usr/bin/env python3
"""Validate skillfs ELF architecture and hash-bound build metadata."""

from __future__ import annotations

import argparse
import hashlib
import struct
import tomllib
from pathlib import Path


def elf_header(blob: bytes, binary: Path) -> tuple[int, int]:
    """Validate the ELF identity and return its (e_type, e_machine)."""
    if len(blob) < 64 or blob[:4] != b"\x7fELF":
        raise ValueError(f"not an ELF executable: {binary}")
    if blob[4] != 2 or blob[5] != 1 or blob[6] != 1:
        raise ValueError(f"not a current 64-bit little-endian ELF: {binary}")
    e_type, e_machine = struct.unpack_from("<HH", blob, 16)
    if e_type not in (2, 3):
        raise ValueError(f"not an executable ELF type: {binary}")
    e_version = struct.unpack_from("<I", blob, 20)[0]
    e_ehsize, e_phentsize, e_phnum = struct.unpack_from("<HHH", blob, 52)
    e_phoff = struct.unpack_from("<Q", blob, 32)[0]
    if e_version != 1 or e_ehsize != 64:
        raise ValueError(f"invalid ELF header version or size: {binary}")
    if e_phnum and (e_phentsize < 56 or e_phoff + e_phnum * e_phentsize > len(blob)):
        raise ValueError(f"ELF program headers are truncated: {binary}")
    return e_type, e_machine


def verify_elf_identity(blob: bytes, binary: Path, arch: str) -> None:
    """Reject non-executable ELF files and mismatched machine types."""
    _, e_machine = elf_header(blob, binary)
    expected = {"x86_64": 62, "aarch64": 183}[arch]
    if e_machine != expected:
        raise ValueError(f"ELF architecture does not match {arch}: {binary}")


def verify_build_metadata(binary: Path, blob: bytes, metadata: Path, version: str, arch: str) -> None:
    """Bind the binary bytes to the requested build identity."""
    build = tomllib.loads(metadata.read_text())
    for key, expected in (("version", version), ("target_os", "linux"), ("target_arch", arch)):
        if build[key] != expected:
            raise ValueError(f"build metadata {key} does not match {expected}")
    if build["binaries"]["skillfs"] != hashlib.sha256(blob).hexdigest():
        raise ValueError("skillfs SHA-256 does not match build metadata")


def verify(binary: Path, arch: str, metadata: Path | None, version: str) -> None:
    """Inspect binary bytes without executing a cross-compiled program."""
    blob = binary.read_bytes()
    verify_elf_identity(blob, binary, arch)
    if metadata is not None:
        verify_build_metadata(binary, blob, metadata, version, arch)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--arch", required=True, choices=("x86_64", "aarch64"))
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--component-version", required=True)
    args = parser.parse_args()
    try:
        verify(args.binary, args.arch, args.metadata, args.component_version)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"ERROR: {error}\n")


if __name__ == "__main__":
    main()
