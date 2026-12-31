## How to get Blowfish FileKey
* offset 0x48  byte[8]   key_metadata
* seed = int.from_bytes(key_meta[META_SEED_OFFSET:META_SEED_OFFSET + 4], "little")
```
$ rm -rf out
$ python extract_scene_int.py ./scene.int ./out/.
offset 0x48  byte[8]   key_metadata: B815A836
```
* file_key = mt_genrand(seed).to_bytes(4, "little")
* or dumpkif.py: key = mt_genrand(int.from_bytes(metadata_raw[4:], 'little'))
```
file_key=mt_genrand(seed): a4b7f678
[*] 归档: scene.int  (4233722 字节)
[*] 条目: 264   Blowfish FileKey = a4b7f678
[*] 输出目录: out
```
* bf = Blowfish(file_key)
