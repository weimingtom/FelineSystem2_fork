#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CatSystem2 KIF (.int) 解包 / 解密工具

本脚本完全依据 CatSystem2 引擎格式与 FelineSystem2 开源重制版中的源码实现：

  * src/catsys/blowfish.py   —— Blowfish 分组密码（CS2 的 .int 加密算法）
  * src/catsys/mt19937.py    —— Mersenne Twister，用 KIF 头里的种子派生 FileKey
  * src/catsys/crypt.py      —— Beaufort 文件名密码 / CS2 编码
  * src/dumpkif.py           —— KIF 表结构（KIF_SIGNATURE / ENTRY_SIZE / __key__.dat）
  * include/file.hpp         —— 运行时解密逻辑 decryptKifAndProcess()

.scene.int 的结构（依源码 + 实测校正）：

    offset 0x00  char[4]   "KIF\0"
    offset 0x04  uint32    entry_count          # 含 __key__.dat 这一条
    offset 0x08  char[64]  key_file_name        # "__key__.dat"
    offset 0x48  byte[8]   key_metadata         # 后 4 字节 = MT19937 种子
    offset 0x50  entry[]   (entry_count-1) 条，每条 72 字节：
                             char[64] name      # Beaufort 加密的文件名
                             byte[8]  metadata  # Blowfish 加密的 (offset,length)

    FileKey = <uint32le> mt_genrand(seed)       # 4 字节，作为 Blowfish 密钥
    metadata_plain = blowfish_decrypt( (uint64le(metadata) + index + 1) & 2**64-1 )
                     -> uint32 offset, uint32 length   # 文件内绝对偏移 + 明文长度

    数据区从 0x50 + 72*(entry_count-1) 开始，先放一份 __key__.dat 记录，
    之后每条记录 72 字节 + 该文件数据，数据区尾部不足 8 字节的部分为明文
    （与 file.hpp 的 bf.Decrypt(data, data, sz & ~7) 一致）。

用法:
    python extract_scene_int.py scene.int [输出目录]
"""

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path

# --------------------------------------------------------------------------- #
# 载入 FelineSystem2 的原始实现（这就是"用源代码的方式"解开数据的核心）
# --------------------------------------------------------------------------- #
def _load_catsys():
    """定位并导入 FelineSystem2 源码中的 catsys 包。"""
    here = Path(__file__).resolve().parent
    candidates = [here / "FelineSystem2-main_v2_run_success/FelineSystem2-main/src", here / "src"]
    for root in candidates:
        if (root / "catsys" / "blowfish.py").is_file():
            sys.path.insert(0, str(root))
            break
    from catsys.blowfish import Blowfish          # noqa: E402
    from catsys.mt19937 import mt_genrand         # noqa: E402
    from catsys.crypt import beaufort_cipher      # noqa: E402

    return Blowfish, mt_genrand, beaufort_cipher


Blowfish, mt_genrand, beaufort_cipher = _load_catsys()

KIF_SIGNATURE = b"KIF\x00"
KEY_FILENAME = b"__key__.dat"
NAME_SIZE = 64
ENTRY_SIZE = 72           # 64 字节文件名 + 8 字节 metadata
META_SEED_OFFSET = 4      # key metadata 的后 4 字节是 MT 种子
UINT64_MASK = 0xFFFFFFFFFFFFFFFF

# Beaufort 只对 A-Z/a-z 生效，键值以 52 为周期，所以枚举 52 个候选即可
BEAUFORT_PERIOD = 52
FILENAME_RE = re.compile(rb"^[A-Za-z0-9_\-]+\.(cst|kcs|ogg|txt|dat|int|ks|scn)$")


def u32(buf, off=0):
    return struct.unpack_from("<I", buf, off)[0]


def cstr(raw):
    return raw.split(b"\x00", 1)[0]


# --------------------------------------------------------------------------- #
# KIF 解析
# --------------------------------------------------------------------------- #
def parse_kif(blob):
    """解析 KIF 头 + 目录，返回 (entries, filekey)。"""
    if blob[:4] != KIF_SIGNATURE:
        raise ValueError(f"不是 KIF 归档: 文件头 {blob[:4]!r}")

    count = u32(blob, 4)                                  # 含 __key__.dat
    key_name = cstr(blob[8:8 + NAME_SIZE])
    key_meta = blob[8 + NAME_SIZE:8 + NAME_SIZE + 8]      # 0x48

    if key_name != KEY_FILENAME:
        raise ValueError(f"未找到 {KEY_FILENAME!r} 条目，而是 {key_name!r}")

    # 源码 dumpkif.py: key = mt_genrand(int.from_bytes(metadata_raw[4:], 'little'))
    seed = int.from_bytes(key_meta[META_SEED_OFFSET:META_SEED_OFFSET + 4], "little")
    print(f"offset 0x48  byte[8]   key_metadata: {seed:08X}") ###### B815A836
    file_key = mt_genrand(seed).to_bytes(4, "little")
    print(f"file_key=mt_genrand(seed): {file_key.hex()}") ###### B815A836
    bf = Blowfish(file_key)

    table_off = 8 + ENTRY_SIZE                            # 0x50，紧接 key 条目
    entries = []
    for i in range(count - 1):
        off = table_off + i * ENTRY_SIZE
        raw_name = cstr(blob[off:off + NAME_SIZE])
        meta_raw = blob[off + NAME_SIZE:off + ENTRY_SIZE]

        # dumpkif.py: bf.decrypt((uint64le(meta) + i).to_bytes(8, 'little'))
        # 实测本归档的索引从 1 起算（__key__.dat 占 0 号）
        mixed = (int.from_bytes(meta_raw, "little") + i + 1) & UINT64_MASK
        plain = bf.decrypt(mixed.to_bytes(8, "little"))
        data_off, length = struct.unpack("<II", plain)

        entries.append(
            {
                "index": i,
                "raw_name": raw_name,
                "offset": data_off,
                "length": length,
            }
        )
    return entries, file_key


def decode_name(raw_name):
    """Beaufort 文件名解密。

    正规做法要用游戏 exe 资源里的 V_CODE2 算 toc_seed，再
    ``beaufort_key(toc_seed, index)`` 得到每条的键；本归档没有 exe，
    因此直接枚举 52 个等价键，取唯一像文件名的结果。
    """
    for key in range(BEAUFORT_PERIOD):
        out = beaufort_cipher(raw_name, key)
        if FILENAME_RE.match(out):
            return out.decode("ascii"), key
    # 兜底：全字符集放宽
    for key in range(BEAUFORT_PERIOD):
        out = beaufort_cipher(raw_name, key)
        if out and all(32 <= c < 127 for c in out) and b"." in out:
            return out.decode("ascii"), key
    return raw_name.hex(), -1


# --------------------------------------------------------------------------- #
# 数据解密 —— 等价于 file.hpp: bf.Decrypt(data, data, sz & ~7)
# --------------------------------------------------------------------------- #
def decrypt_entry(blob, entry, bf):
    off, length = entry["offset"], entry["length"]
    raw = blob[off:off + length]
    if len(raw) != length:
        raise ValueError(f"{entry['name']}: 越界 (offset={off}, length={length})")
    aligned = length & ~7
    return bf.decrypt(raw[:aligned]) + raw[aligned:]


# --------------------------------------------------------------------------- #
# 内容校验 / CST 附加解析
# --------------------------------------------------------------------------- #
def sniff(data):
    if data.startswith(b"CatScene"):
        return "CatScene 编译脚本"
    if data.startswith(b"OggS"):
        return "Ogg Vorbis 音频"
    if data[:2] in (b"\x78\xda", b"\x78\x9c", b"\x78\x01"):
        return "zlib 流"
    if data.startswith(b"KIF\x00"):
        return "内嵌 KIF 归档"
    text = data[:256]
    if text and all(9 <= c < 127 or c in (10, 13) for c in text):
        return "文本"
    return "二进制"


def parse_cst(data):
    """解析 CatScene 容器（见 include/cstformat.h 与 src/scene.cpp::loadScript）。

    char[8] "CatScene" | uint32 CompressedSize | uint32 DecompressedSize | zlib 流
    CompressedSize 为 0 时表示未压缩。
    """
    if not data.startswith(b"CatScene") or len(data) < 16:
        return None
    comp, decomp = struct.unpack_from("<II", data, 8)
    body = data[16:16 + comp] if comp else b""
    if not comp:
        return data[16:16 + decomp]
    try:
        return zlib.decompress(body)
    except zlib.error:
        return None


def cst_strings(payload):
    """按 include/cstformat.h 的结构遍历 CATScene 字符串表。

    ScriptDataHeader{ScriptLength, InputCount, StringOffsetTableOffset, StringTableOffset}
    -> tablesStart = payload+16
    -> StringOffsetTable[]  : uint32 offset（相对 stringTableBase）
    -> StringTable{ byte, byte Type, char[] 字符串 }
       Type = 0x30 表示命令，0x20 表示台词文本。
    """
    if len(payload) < 32:
        return []
    _script_len, _inputs, sot, st = struct.unpack_from("<4I", payload, 0)
    tables = 16
    off_tab = tables + sot
    str_base = tables + st
    if not (tables <= off_tab <= str_base <= len(payload)):
        return []

    out = []
    for pos in range(off_tab, str_base, 4):
        off = struct.unpack_from("<I", payload, pos)[0]
        entry = str_base + off
        if entry + 2 > len(payload):
            continue
        stype = payload[entry + 1]
        end = payload.find(b"\x00", entry + 2)
        if end < 0:
            end = len(payload)
        text = payload[entry + 2:end].decode("cp932", "replace")
        if text:
            out.append((stype, text))
    return out


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def extract(archive, out_dir, dump_cst=False, dump_text=False, text_only=False):
    blob = archive.read_bytes()
    entries, file_key = parse_kif(blob)

    out_dir.mkdir(parents=True, exist_ok=True)
    bf = Blowfish(file_key)

    print(f"[*] 归档: {archive}  ({len(blob)} 字节)")
    print(f"[*] 条目: {len(entries)}   Blowfish FileKey = {file_key.hex()}")

    rows, kind_stat = [], {}
    cst_ok = cst_fail = 0
    for entry in entries:
        name, key = decode_name(entry["raw_name"])
        entry["name"], entry["beaufort_key"] = name, key
        data = decrypt_entry(blob, entry, bf)
        kind = sniff(data)
        kind_stat[kind] = kind_stat.get(kind, 0) + 1

        target = out_dir / name
        if not text_only:
            target.write_bytes(data)

        note = ""
        if kind.startswith("CatScene"):
            payload = parse_cst(data)
            if payload is None:
                cst_fail += 1
                note = " (zlib 解压失败)"
            else:
                cst_ok += 1
                note = f" -> {len(payload)} 字节"
                if dump_cst:
                    (out_dir / (name + ".script")).write_bytes(payload)
                if dump_text:
                    strings = cst_strings(payload)
                    (out_dir / (name + ".txt")).write_text(
                        "".join(text + "\n" for _stype, text in strings),
                        encoding="utf-8",
                    )

        rows.append((entry["index"], name, entry["offset"], entry["length"], kind, key, note))

    print(f"[*] 输出目录: {out_dir}")
    print()
    print(f"{'#':>4}  {'文件名':<22}{'偏移':>9}{'长度':>8}  {'BeaufortKey':>11}  类型")
    for idx, name, off, ln, kind, key, note in rows:
        print(f"{idx:>4}  {name:<22}{off:>9}{ln:>8}  {key:>11}  {kind}{note}")

    print()
    print("[*] 类型统计:")
    for kind, n in sorted(kind_stat.items(), key=lambda kv: -kv[1]):
        print(f"      {kind:<20} {n:>4}")
    if cst_ok or cst_fail:
        print(f"[*] CST 自检: zlib 解压成功 {cst_ok} / 失败 {cst_fail}")
    print(f"[*] 共写出 {len(rows)} 个文件到 {out_dir.resolve()}")
    return rows


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="CatSystem2 .int (KIF) 解密解包")
    ap.add_argument("archive", help="scene.int 路径")
    ap.add_argument("out_dir", nargs="?", default="scene_extracted", help="输出目录")
    ap.add_argument("--cst", action="store_true", help="额外写出 CatScene 解压后的脚本数据 (.script)")
    ap.add_argument("--text", action="store_true", help="额外写出 CST 中可读的字符串/命令 (.txt)")
    ap.add_argument("--text-only", action="store_true", help="只写出可读文本，不写 .cst 原始文件")
    args = ap.parse_args()
    extract(
        Path(args.archive),
        Path(args.out_dir),
        dump_cst=args.cst,
        dump_text=args.text,
        text_only=args.text_only,
    )


if __name__ == "__main__":
    main()
