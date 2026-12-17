#!/usr/bin/env python3
"""Recover a full Flash v5 directory into a NEW image; inspect only by default."""
import argparse
from pathlib import Path
import struct
import zlib

PAGE = 4096
HEADER = struct.Struct('<4sIIIHHHBBI')


def spare_page(data):
    if len(data) != 32 * PAGE:
        raise ValueError('需要完整的 128 KiB Flash 电池存档。')
    records = {}
    suspect = None
    for i in range(32):
        p = data[i * PAGE:(i + 1) * PAGE]
        if i >= 30 and p == b'\xff' * PAGE:
            continue
        magic, seq, sig, crc, version, size, seed, slot, _, hcrc = HEADER.unpack_from(p)
        end = (64 if slot == 28 else 256) + size + seed
        if (magic != b'MNSV' or version != 5 or p[63] != 0xa5 or
                not (slot < 29 if i < 30 else slot == 29) or end > PAGE or
                zlib.crc32(p[64:end]) != crc):
            raise ValueError(f'第 {i} 页不符合此恢复方案；未写入。')
        diff = zlib.crc32(p[:24]) ^ hcrc
        if diff:
            # Only the observed isolated header-CRC bit fault is in scope.
            if i >= 30 or suspect is not None or diff & (diff - 1):
                raise ValueError('页头损坏不明确；未写入。')
            suspect = (i, slot, seq, sig)
        elif i < 30:
            if slot in records:
                raise ValueError('有效记录槽重复；未写入。')
            records[slot] = (seq, sig)
    if suspect is None or len(records) != 29:
        raise ValueError('不是已核实的 29 槽齐全、唯一备用页头损坏的情况。')
    page, slot, seq, sig = suspect
    current, signature = records[slot]
    if sig != signature or not 0 < ((current - seq) & 0xffffffff) < 0x80000000:
        raise ValueError('无法确认该槽有较新的有效副本；未写入。')
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, help='新的 .sav 路径；不覆盖已有文件')
    args = parser.parse_args()
    try:
        data = args.source.read_bytes()
        page = spare_page(data)
        print(f'已验证全部 29 个进度槽。可在副本中将物理页 {page} 恢复为空白备用页。')
        if args.output:
            with args.output.open('xb') as out:
                out.write(data[:page * PAGE] + b'\xff' * PAGE + data[(page + 1) * PAGE:])
            print(f'已生成 {args.output}；原档未改动。')
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
