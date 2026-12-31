# scene.int 解密报告（CatSystem2 / KIF 归档）

> 依据引擎源码：`FelineSystem2-main/src/{catsys/blowfish.py, catsys/mt19937.py, catsys/crypt.py, dumpkif.py}` 与
> `include/{file.hpp, cstformat.h}`、`src/scene.cpp`。
> 工具脚本：[extract_scene_int.py](extract_scene_int.py)

---

## 1. 结论先说

`scene.int` 是一个 **KIF 归档**（不是单个加密文件），里面装的是 **264 个编译后的剧情脚本 `.cst`**。
"加密"只发生在两层，全部由 Blowfish(ECB) 实现：

| 层次 | 对象 | 算法 | 密钥来源 |
| :--- | :--- | :--- | :--- |
| ① 目录层 | 每条记录的 `offset/length` | Blowfish 解密 + 索引加法 | 归档内 `__key__.dat` 记录的 8 字节 metadata |
| ② 数据层 | 每个文件的全部内容 | Blowfish 解密（前 `len & ~7` 字节） | 同上，4 字节 FileKey |
| ③ 文件名层 | 64 字节文件名字段 | Beaufort 字母密码（非 Blowfish） | 游戏 exe 的 V_CODE2 → `toc_seed` |

实测结果：**264 条全部解出，264/264 个 `.cst` 的 zlib 流解压成功，长度与 `kif.fs2` 记录逐条吻合（263/263）**。
上表的"密钥"最终是同一个 4 字节值：

```
FileKey = a4 b7 f6 78
```

---

## 2. 文件结构（按实测校正后的布局）

```
0x0000  char[4]   "KIF\0"                     签名
0x0004  uint32    0x00000109 = 265            条目数（含 __key__.dat 这一条）
0x0008  char[64]  "__key__.dat\0..."          密钥文件名
0x0048  byte[8]   17 bc 46 5b 36 a8 15 b8     密钥 metadata
0x0050  entry[265-1]                          目录，每条 72 字节：
          char[64]  name        Beaufort 加密的文件名（如 "xkvhp_pe.mVT"）
          byte[8]   metadata    Blowfish 加密的 {uint32 offset, uint32 length}
0x4A90  ---- 数据区开始 = 0x50 + 72*264 ----
         __key__.dat 的目录副本（72 字节）
         data[0]                                     ← 0x4AD8, 81 字节
         目录副本（72 字节）
         data[1]                                     ← 0x4B71, 81 字节
         ...
0x4099FA 文件末尾
```

两个容易踩的坑（源码里也看不出来的地方，靠实测确认）：

1. **数据区交错存放了一份目录副本**：每个文件数据之后紧跟一条 72 字节的"文件名+metadata"记录。
   所以 `offset[i+1] = offset[i] + length[i] + 72`，**不能**用长度顺序累加去推偏移
   ——`kif.fs2` 里那份偏移就是这么算歪的：它对 `scene.int` 给出的第一条是 `wind.kcs @12414`，
   而 12414 落在目录区内部；对 `pcm_f.int` 甚至给出 256316332 这种超过文件大小的偏移。
   **本归档自带目录才是权威**，脚本从文件自身解析，不依赖 `kif.fs2`。
2. **每条数据的最后 `length % 8` 个字节是明文**（Blowfish 只处理整块）。这与
   `include/file.hpp` 的 `bf.Decrypt(data, data, sz & ~7)` 完全一致。

---

## 3. 解密算法（逐步对应源码）

### 3.1 派生 FileKey —— `src/dumpkif.py` + `catsys/mt19937.py`

```python
key_meta = blob[0x48:0x50]                     # 17bc465b 36a815b8
seed     = int.from_bytes(key_meta[4:], 'little')   # 0xb815a836
file_key = mt_genrand(seed).to_bytes(4, 'little')   # 0x78f6b7a4 -> "a4b7f678"
```

源码：`dumpkif.py:58  key = gen_file_key(metadata_raw[4:])` / `gen_file_key = mt_genrand(seed).to_bytes(4,'little')`。
得到的 `a4b7f678` 与本仓库 `assets/kif.fs2` 中 `scene.int` 的 FileKey 完全一致，可作交叉验证。

### 3.2 解目录 —— `dumpkif.py` + `catsys/blowfish.py`

```python
for i in range(264):
    meta = blob[0x50 + i*72 + 64 : 0x50 + i*72 + 72]      # 8 字节密文
    v    = (int.from_bytes(meta, 'little') + i + 1) & 0xFFFF_FFFF_FFFF_FFFF
    off, length = struct.unpack('<II', blowfish_decrypt(v.to_bytes(8, 'little')))
```

源码 `dumpkif.py:70`：

```python
metadata = bf.decrypt((int.from_bytes(metadata_raw, "little") + i).to_bytes(8, "little"))
```

> ⚠️ 源码里 `+ i` 的 `i` 是**含 `__key__.dat` 的遍历序号**（key 占 0 号）。
> 我们的表里 `i` 从 0 开始且不含 key，所以写成 `+ i + 1` 才等价。
> 这一步错了会得到一堆看似随机的 `offset/length`。

### 3.3 解数据 —— `include/file.hpp:200 decryptKifAndProcess()`

```python
raw  = blob[off:off+length]
n    = length & ~7
data = blowfish_decrypt(raw[:n]) + raw[n:]        # 尾部余数字节原样保留
```

### 3.4 解文件名 —— `catsys/crypt.py` Beaufort

存储的文件名只对 `A-Z/a-z` 做了 +key 位移（52 字符表），键是**每条一个字节**且随索引变化：

```python
key_i = ((mt_genrand(toc_seed + i) >>24) + (>>16) + (>>8) + (>>0)) & 0xFF   # beaufort_key()
name  = beaufort_cipher(raw_name, key_i)
```

`toc_seed = vcode_seed(V_CODE2)`，V_CODE2 来自游戏 exe 的资源节。**本工作区没有游戏 exe**，
因此脚本改为枚举 `key ∈ [0,52)`（该密码以 52 为周期，等价键只有 52 个），
取唯一符合文件名字法的结果——264 条全部**唯一命中**，且与 `kif.fs2` 里的明文名一致：

```
xkvhp_pe.mVT      --(k=28)-->  amane_cm.cst
REPBJ_HHRYZR.Clj  --(k= 8)-->  amane_edSKIP.cst
REP_001.Hqo       --(k= 8)-->  ama_001.cst
```

### 3.5 脚本自身还是压缩的 —— `cstformat.h` + `scene.cpp:loadScript()`

```c
typedef struct { char FileSignature[8]; uint32 CompressedSize; uint32 DecompressedSize; } CSTHeader;  // 16 字节
```

`CatScene` + 两个 uint32 + 一段 zlib 流。解压后是 `ScriptDataHeader`
（`ScriptLength, InputCount, StringOffsetTableOffset, StringTableOffset`）+ 偏移表 + 字符串表；
字符串表项 `{byte, byte Type, char[]}` 中 `Type = 0x30` 是命令、`0x20` 是台词。

---

## 4. 验证

| 检查项 | 结果 |
| :--- | :--- |
| 目录 264 条 metadata 解密 | 264/264 得到合法 `offset/length`（无越界、无 0 长度） |
| 偏移链自洽 `off[i+1] == off[i]+len[i]+72` | 263/263 全部成立 |
| 长度与 `assets/kif.fs2` 逐条比对 | 263/263 一致（`kif.fs2` 多出一条本归档没有的 `wind.kcs`） |
| 解密后文件类型 | 264 个全部以 `CatScene` 开头 |
| 内嵌 zlib 解压 | **264/264 成功**，且解压长度 == `DecompressedSize` |
| 同一脚本跑 `pcm_f/g/h.int`、`se.int` | 717/996/775/1174 条，越界 0、偏移链异常 0，文件名解出 `*.ogg` |

`264/264 zlib 成功` 是目前最强的正确性证据：Blowfish 只要错一个字节，zlib 头就会崩。

---

## 5. 用法

```bash
# 解出 264 个 .cst 原始文件
python extract_scene_int.py scene.int scene_extracted

# 额外解压 CatScene 得到的脚本数据 / 还原成可读文本
python extract_scene_int.py scene.int scene_extracted --cst
python extract_scene_int.py scene.int scene_text --text --text-only

# 同样适用于其它 .int（pcm_*.int / se.int 里是 ogg）
python extract_scene_int.py se.int se_extracted
```

产出：

* `scene_extracted/` —— 264 个 `.cst`（`CatScene` 容器原文，可直接被引擎读取）
* `scene_text/` —— 264 个 `.txt`（命令 + 台词，逐行还原，例：`ama_001.cst.txt`）

示例（`scene_text/ama_001.cst.txt` 节选）：

```
scene Light_Woman?_Heavy_Woman?
str 3 Light_Woman?_Heavy_Woman?
view 1 meswnd02
\fnJuly [15,] [2011,] [07]:30 [-] [Mihama] [Academy] [-] [School] [Gate]\fn
bg 0 bg03 0 0 0
rdraw 30
\fn―When [it] [comes] [to] [women,] [the] [ideal] [is] [small,] [soft,] [cute,] ...
```

---

## 6. 条目一览（前 12 条）

| # | 文件名 | 偏移 | 长度 | 解压后 |
| --: | :--- | --: | --: | --: |
| 0 | amane_cm.cst | 19160 | 81 | 74 |
| 1 | amane_ed.cst | 19313 | 81 | — |
| 2 | amane_edSKIP.cst | 19466 | 125 | — |
| 3 | ama_001.cst | 19663 | 38456 | 177399 |
| 4 | ama_002.cst | 58191 | 49071 | — |
| 5 | ama_003.cst | 107334 | 10579 | — |
| … | … | … | … | … |
| 263 | yum_011.cst | 4196687 | 37035 | 121752 |

完整清单由脚本运行时打印，`--text` 生成的 `.txt` 目录同样按索引排列。
