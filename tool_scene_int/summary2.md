# CatSystem2 `.int` 解包工具汇总

> 相关工具已逐个核实源码与仓库状态（读过 GARbro 的 `ArcINT.cs`、arc_unpacker 的 `int_archive_decoder.cc`）。

---

## 一句话结论

**KIF / `.int` 格式有成熟开源工具**，但关键卡点在于：多数工具**需要从游戏 exe 里取 V_CODE2 才能算出 TocSeed**（文件名层），仅凭 `__key__.dat` 给出的那个 4 字节 FileKey 不够。

---

## 工具对比

| 工具 | 形态 | 能力 | 需要游戏 exe？ |
| :--- | :--- | :--- | :--- |
| [GARbro](https://github.com/morkt/GARbro)（活跃分支 [crskycode/GARbro](https://github.com/crskycode/GARbro) ⭐819、[lifegpc/GARbro](https://git.lifegpc.com/lifegpc/GARbro)） | C# / GUI | **.int 解包 + 回封**、HG-3/HG-2、fes、`.cst` 预览 | 是（或用内置游戏方案 / 手输 key） |
| [arc_unpacker](https://github.com/vn-tools/arc_unpacker) ⭐671 | C++ / CLI | `int_archive_decoder.cc`，批量解包 | 是（自动找同目录 `*.exe`，找不到直接报 `No executables found`） |
| exkifint（[asmodean 原版](http://asmodean.reverse.net/pages/exkifint.html)，[C++ 源码镜像](https://github.com/regomne/chinesize/tree/master/CatSystem2/exkifint)） | C++ / CLI | 最早的参考实现，很多工具的上游 | 是 |
| [TriggersTools.CatSystem2](https://github.com/trigger-segfault/TriggersTools.CatSystem2) ⭐80 | C# / 库 | KIF 读写、CST 解析、HG-3、key 文件生成；[wiki 文档最全](https://github-wiki-see.page/m/trigger-segfault/TriggersTools.CatSystem2/wiki/KIF-Archive) | 是（库给接口，自己喂 V_CODE2） |
| [catsystem-py](https://github.com/trigger-segfault/catsystem-py) ⭐27 | Python / 库+exe | `src/catsys/arcs/Kif.py` —— **本仓库 `crypt.py / blowfish.py / mt19937.py` 正是它的上游**；另附 `cs2_tool.exe`、`cs2_decompile.exe` | 是 |
| [CatSystem2Tool](https://github.com/akiWagashi/CatSystem2Tool) | C# / CLI | `-e` 解包、`-c` 封包（可指定 mtseed） | 需要 “name mapping string”（由 exe 生成，可用 GARbro 取） |
| [GrisaiaExtractor](https://github.com/trigger-segfault/GrisaiaExtractor) ⭐15 | C# / GUI | exkifint 的图形包装，专为 Grisaia 系列（本工程素材正是它） | 是 |
| [CatSceneEditor](https://github.com/marcussacana/CatSceneEditor) ⭐46 | C# / GUI | 解包**之后**改 `.cst` 文本 | 否 |

GARbro 里对应代码就是 `ArcFormats/CatSystem/{ArcINT, ArcHG3, ArcHG2, ArcDAT}.cs`，`ArcINT` 的 `CanWrite = true`，所以**反封包**也能做。

---

## 一个有用的发现：GARbro 的实现和我们逐行一致

读 `ArcINT.cs` 可见，它的做法和 [extract_scene_int.py](extract_scene_int.py) 完全对应：

```csharp
uint seed = ReadUInt32(current_offset + 0x44);      // 0x4C，就是我们算 0xb815a836 的位置
var twister = new MersenneTwister(seed);
byte[] blowfish_key = BitConverter.GetBytes(twister.Rand());   // → a4 b7 f6 78
...
current_offset += 0x48;                             // 步长 72
uint offset = ReadUInt32(current_offset+0x40) + (uint)i;       // 就是"加索引"
blowfish.Decipher(ref offset, ref size);
...
arc.Encryption.Decipher(data, data.Length/8*8);     // 尾部余数不解密
```

这反过来验证了我们那份解析没有走偏。

---

## 三个"钥匙"别混

| 名字 | 来源 | 用途 | 缺失后果 |
| :--- | :--- | :--- | :--- |
| **V_CODE2** | 游戏 exe 的资源节 | 输入 | — |
| **TocSeed** | `vcode_seed(V_CODE2)` | 文件名 Beaufort 密码 | 目录能解、文件名是乱码 |
| **FileKey**（4 字节） | `__key__.dat` 的 seed → `mt_genrand` | 目录 metadata + 数据 Blowfish | 全部解不开 |

所以"工具用不了"通常只卡在 **TocSeed** 上，而**本工程恰好没有 exe**。三条可选路径：

1. 用我们的 [extract_scene_int.py](extract_scene_int.py)：因为 Beaufort 键以 52 为周期，枚举 52 个键就能唯一还原文件名（264/264 全部唯一命中），**完全不需要 exe**；
2. 给 GARbro 手输 TocSeed（32 位整数），之后解 `.int`、看 HG-3 都能用它；
3. 如果你手上有该作的原版 exe，直接用 arc_unpacker / exkifint：把 exe 和 `.int` 放同目录，`arc_unpacker --dec cat_system/int_archive_decoder scene.int` 之类一条命令搞定。

---

## 选型建议

* **只是想看图 / 听歌 / 看脚本**：GARbro（GUI，最省事，还能回封）。
* **批处理、写脚本**：`catsystem-py`（Python，和当前代码同源）或 arc_unpacker（CLI）。
* **要分析格式本身**：TriggersTools.CatSystem2 的 wiki + asmodean 的 exkifint 源码，是质量最高的两份文档。
* **没有 exe 又要解**：用我们这份脚本，或把它的 52 键枚举思路套到 catsystem-py 的 `Kif.py` 上。

---

## 延伸

需要的话，可以把 [extract_scene_int.py](extract_scene_int.py) 再扩一版：支持直接喂 exe 走正规 `toc_seed` 流程，或反向导出 264 条文件的 Beaufort 键供 GARbro 这类工具使用。
