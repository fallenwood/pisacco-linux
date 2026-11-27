#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Offline temporary-boot image with unchanged Linux bytes and only the observer DTB delta.

First reproduce the accepted shim/Android image exactly. No flash, boot command,
rootfs/runtime mutation, kernel recompilation or native success claim.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess

from bootimg import pack, parse_stock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('observer_dtb', ROOT / 'tools/prepare-battery-observer-dtb.py')
dtb_policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dtb_policy)
require = dtb_policy.require
digest = dtb_policy.digest


def pointer(blob, offset, register):
    """Decode one audited ADRP + ADD pair, not a guessed file-length delimiter."""
    require(0 <= offset and offset + 8 <= len(blob), 'Truncated shim pointer')
    adrp, add = struct.unpack_from('<II', blob, offset)
    if adrp == 0xd503201f and add & 0x9f00001f == 0x10000000 | register:
        # LLD relaxes nearby ADRP+ADD into NOP+ADR; still an exact audited pair.
        immediate = ((add >> 29) & 3) | (((add >> 5) & 0x7ffff) << 2)
        if immediate & (1 << 20):
            immediate -= 1 << 21
        return offset + 4 + immediate
    require(adrp & 0x9f00001f == 0x90000000 | register, 'Unexpected shim ADRP')
    require(add & 0xffc003ff == 0x91000000 | (register << 5) | register,
            'Unexpected shim ADD or shifted immediate')
    immediate = ((adrp >> 29) & 3) | (((adrp >> 5) & 0x7ffff) << 2)
    if immediate & (1 << 20):
        immediate -= 1 << 21
    return (offset & ~0xfff) + (immediate << 12) + ((add >> 10) & 0xfff)


def extract_linux(original, baseline_dtb):
    info = parse_stock(original)
    offset, length = info['page_size'], struct.unpack_from('<I', original, 8)[0]
    shim = original[offset:offset + length]
    require(len(shim) == length and pack(original, shim) == original, 'Baseline boot cannot reproduce exactly')
    require(shim[56:60] == b'ARMd' and struct.unpack_from('<Q', shim, 16)[0] == len(shim),
            'Different shim header/payload size')
    # copydown.S entry+16 is the copy-entry pointer. The first24 bytes of
    # copy_entry contain _start, linux_image and linux_end ADRP/ADD pairs.
    copy_entry = pointer(shim, 80, 9)
    require(copy_entry % 4096 == 0 and 0x200000 < copy_entry < len(shim), 'Invalid copy trampoline')
    start = pointer(shim, copy_entry, 10)
    begin = pointer(shim, copy_entry + 8, 11)
    end = pointer(shim, copy_entry + 16, 12)
    require(start == 0 and begin == 0x200000 and begin + 64 <= end <= copy_entry and
            copy_entry - end < 4096, 'Different Linux/copydown layout')
    linux = shim[begin:end]
    require(linux[56:60] == b'ARMd', 'Missing embedded Linux ARM64 header')
    require(shim.count(baseline_dtb) == 1, 'Runtime DTB not unique in accepted shim')
    dtb_offset = shim.find(baseline_dtb)
    require(copy_entry < dtb_offset and dtb_offset % 8 == 0 and
            dtb_offset + len(baseline_dtb) <= len(shim) and
            not any(shim[dtb_offset + len(baseline_dtb):]) and
            len(shim) - dtb_offset - len(baseline_dtb) < 8, 'Different appended runtime-DTB layout')
    return linux, shim, {'linux_image': begin, 'linux_end': end, 'copy_entry': copy_entry,
                        'runtime_dtb': dtb_offset}


def assemble(linux, dtb, directory, name):
    image_path, dtb_path = directory / 'Image', directory / (name + '.dtb')
    dtb_path.write_bytes(dtb)
    obj, elf, raw = [directory / (name + suffix) for suffix in ('.o', '.elf', '.bin')]
    subprocess.run(['clang', '--target=aarch64-linux-gnu', '-c', '-x', 'assembler-with-cpp',
                    '-DIMAGE_PATH="' + str(image_path) + '"', '-DDTB_PATH="' + str(dtb_path) + '"',
                    str(ROOT / 'shim/copydown.S'), '-o', str(obj)], check=True)
    subprocess.run(['ld.lld', '--image-base=0', '-Ttext=0', '--entry=_start', str(obj), '-o', str(elf)], check=True)
    subprocess.run(['llvm-objcopy', '-O', 'binary', str(elf), str(raw)], check=True)
    table = subprocess.check_output(['llvm-nm', '-n', str(elf)], text=True)
    (directory / (name + '.symbols')).write_text(table)
    symbols = {p[2]: int(p[0], 16) for line in table.splitlines() if len(p := line.split()) == 3}
    shim = raw.read_bytes()
    require(shim[symbols['linux_image']:symbols['linux_end']] == linux, 'Linux bytes changed')
    require(shim[symbols['runtime_dtb']:symbols['runtime_dtb_end']] == dtb, 'Runtime DTB readback differs')
    require(symbols['linux_image'] == 0x200000 and symbols['copy_entry'] >= symbols['linux_end'] and
            symbols['runtime_dtb'] % 8 == 0 and symbols['image_end'] == len(shim), 'New shim layout invalid')
    require(struct.unpack_from('<Q', shim, 16)[0] == len(shim) and shim[56:60] == b'ARMd', 'New shim header invalid')
    return shim, symbols


def prepare(boot_path, runtime_path, candidate_manifest_path, output):
    paths = [dtb_policy.protected_path(p) for p in (boot_path, runtime_path, candidate_manifest_path, output)]
    boot_path, runtime_path, candidate_manifest_path, output = paths
    original, runtime_bytes = boot_path.read_bytes(), runtime_path.read_bytes()
    runtime = json.loads(runtime_bytes)
    require(runtime['build']['kernel_release'] == dtb_policy.RELEASE and
            runtime['build']['boot_image_sha256'] == digest(original), 'Accepted runtime/boot binding differs')
    candidate_bytes = candidate_manifest_path.read_bytes()
    candidates = json.loads(candidate_bytes)
    require(candidates['baseline_runtime_manifest_sha256'] == digest(runtime_bytes) and
            candidates['preparer_sha256'] == digest(Path(dtb_policy.__file__).read_bytes()) and
            candidates['overlay_source_sha256'] == digest(dtb_policy.SOURCE.read_bytes()), 'DTB preparation binding changed')
    parent = candidate_manifest_path.parent
    baseline = (parent / 'baseline.dtb').read_bytes()
    choice = candidates['candidates']['identity-bound']
    candidate = dtb_policy.protected_path(Path(choice['dtb_file'])).read_bytes()
    require(digest(baseline) == candidates['baseline_DTB_sha256'] and
            digest(candidate) == choice['dtb_sha256'] and choice['observer_read_permission'] is False,
            'Candidate DTB changed or sampling incorrectly enabled')
    before, metadata = dtb_policy.validate_baseline(baseline, runtime)
    after, new_metadata = dtb_policy.strict_tree(candidate)
    dtb_policy.validate_delta(before, after, metadata, new_metadata, True)
    linux, original_shim, old_layout = extract_linux(original, baseline)
    version = subprocess.check_output(['clang', '--version'], text=True).splitlines()[0]
    require('clang version 22.1.8 ' in version, 'Matching LLVM22.1.8 required')
    for key in ('LD_PRELOAD', 'LIBRARY_PATH', 'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH'):
        require(not os.environ.get(key), 'Unreviewed assembler/linker override: ' + key)
    output.mkdir(mode=0o700)
    (output / 'Image').write_bytes(linux)
    reproduced, symbols = assemble(linux, baseline, output, 'reproduced-baseline')
    require(reproduced == original_shim and pack(original, reproduced) == original,
            'Current source/toolchain cannot reproduce accepted shim/boot byte-for-byte; no candidate boot')
    require(all(symbols[k] == v for k, v in old_layout.items()), 'Decoded/linked baseline layout disagrees')
    new_shim, new_symbols = assemble(linux, candidate, output, 'observer')
    require(new_symbols['linux_image'] == symbols['linux_image'] and new_symbols['linux_end'] == symbols['linux_end'] and
            new_symbols['copy_entry'] == symbols['copy_entry'] and new_symbols['runtime_dtb'] == symbols['runtime_dtb'],
            'Linux/copy/trampoline/DTB start relocated')
    # Only the shim size field and audited ADRP/ADD for runtime_dtb_end may
    # differ before the DTB. All other shim instructions and Linux stay exact.
    dtb_start = symbols['runtime_dtb']
    changed_words = [off for off in range(0, dtb_start, 4) if new_shim[off:off+4] != original_shim[off:off+4]]
    expected_end = symbols['runtime_dtb_end']
    end_pairs = []
    for off in range(symbols['copy_entry'], dtb_start - 7, 4):
        try:
            if pointer(original_shim, off, 12) == expected_end:
                end_pairs.append(off)
        except ValueError:
            continue
    require(len(end_pairs) == 1, 'Runtime-DTB end pointer not uniquely audited')
    allowed_words = {16, 20, end_pairs[0], end_pairs[0] + 4}
    require(set(changed_words) <= allowed_words, 'Unexpected shim/kernel word changed')
    require(pointer(new_shim, end_pairs[0], 12) == new_symbols['runtime_dtb_end'], 'New DTB cache-clean endpoint invalid')
    image = pack(original, new_shim)
    require(parse_stock(image)['dtb'] == parse_stock(original)['dtb'], 'ABL stock DTB field changed')
    (output / 'boot-pm7250b-readtrial.img').write_bytes(image)
    receipt = {'status': 'offline_temporary_fastboot_candidate_not_booted_no_flash_or_kexec',
               'kernel_release': dtb_policy.RELEASE, 'baseline_runtime_manifest_sha256': digest(runtime_bytes),
               'DTB_candidate_manifest_sha256': digest(candidate_bytes),
               'baseline_boot_sha256': digest(original), 'baseline_boot_bytes': len(original),
               'candidate_boot_sha256': digest(image), 'candidate_boot_bytes': len(image),
               'candidate_boot_file': str((output / 'boot-pm7250b-readtrial.img').relative_to(ROOT)),
               'Linux_sha256': digest(linux), 'Linux_bytes_unchanged': True,
               'accepted_shim_and_boot_reproduced_byte_exact': True,
               'only_new_runtime_DTB_shim_size_end_pointer_and_Android_header_metadata_changed': True,
               'changed_shim_words_before_DTB': changed_words,
               'all_other_shim_instructions_ABL_DTB_initramfs_config_and_module_ABI_unchanged': True,
               'old_layout': old_layout, 'candidate_layout': {k: new_symbols[k] for k in symbols if k in new_symbols},
               'source_sha256': {'shim/copydown.S': digest((ROOT / 'shim/copydown.S').read_bytes()),
                                 'tools/prepare-battery-observer-boot.py': digest(Path(__file__).read_bytes()),
                                 'tools/bootimg.py': digest((ROOT / 'tools/bootimg.py').read_bytes())},
               'compiler': version, 'FDT_sha256': digest(candidate),
               'new_parent_probe_identity_reads_if_temporarily_booted': True,
               'observer_sampling_permission': False, 'SOC_or75percent_control_implemented': False,
               'runtime_and_PID1_collector_staged_or_authorized_here': False,
               'phone_contact_boot_flash_kexec_NV_or_PM_IO': False}
    (output / 'manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--boot', type=Path, required=True)
    parser.add_argument('--runtime-manifest', type=Path, required=True)
    parser.add_argument('--DTB-candidate-manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    prepare(args.boot, args.runtime_manifest, args.DTB_candidate_manifest, args.output)
    print('Temporary observer boot candidate verified offline; no boot, flash, kexec, PMIC I/O or runtime activation.')


if __name__ == '__main__':
    main()
