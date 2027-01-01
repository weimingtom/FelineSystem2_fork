# FelineSystem2_fork
[WIP] My fork of kokseen1/FelineSystem2

## How to build for Msys2
* Double click ucrt64.exe (MSYS2 UCRT64) to launch msys2
* 
* (mingw64: signature from "Christoph Reiter (MSYS2 development key) <reiter.christoph@gmail.com>" is unknown trust)
* (see https://github.com/sandboxie-plus/Sandboxie/issues/3466)
* rm -rf /etc/pacman.d/gnupg/ && pacman-key --init && while ! pacman-key --populate msys2; do continue; done
* 
* $ pacman -Sy
* 
* $ pacman -S make 
* (not need) $ pacman -S ucrt64/mingw-w64-ucrt-x86_64-make 
* $ pacman -S ucrt64/mingw-w64-ucrt-x86_64-gcc 
* $ pacman -S ucrt64/mingw-w64-ucrt-x86_64-SDL2_mixer 
* $ pacman -S ucrt64/mingw-w64-ucrt-x86_64-SDL2_ttf 
* $ pacman -S ucrt64/mingw-w64-ucrt-x86_64-gdb
* 
* make -f Makefile.msys2 clean
* make -f Makefile.msys2 -j8
* make -f Makefile.msys2 test
* make -f Makefile.msys2 debug

## How to build for xubuntu 20.04 64bit
* sudo apt update
* sudo apt install make gcc g++ gdb lftp
* sudo apt install libsdl2-dev libsdl2-mixer-dev libsdl2-ttf-dev
* make clean
* make -j8
* make test
* make debug

## How to get Blowfish FileKey
* https://github.com/weimingtom/FelineSystem2_fork/blob/master/tool_scene_int/README.md
```
$ rm -rf out
$ python extract_scene_int.py ./scene.int ./out/.
```
* https://github.com/weimingtom/FelineSystem2_fork/blob/master/tool_scene_int/summary.md
* https://github.com/weimingtom/FelineSystem2_fork/blob/master/tool_scene_int/summary2.md
* https://github.com/weimingtom/FelineSystem2_fork/blob/master/tool_scene_int/SCENE_INT.md

## Why does not image.int work ?
* See also USE_HG3_PATH in include/file.hpp, https://github.com/weimingtom/FelineSystem2_fork/blob/master/include/file.hpp
* =====================
* If USE_HG3_PATH == 1, extract .hg3 files to ./build/apps/assets/image/.
* And extract any image.int (I use 灰色的果实（グリザイアの果実）.zip, this is 汉化版 (??? from touchgal ??? not sure) ) by garbro (need to choose game name), then put *.hg3 files to ./build/apps/assets/image/., then run 'make -f Makefile.msys2 test'
* =====================
* If USE_HG3_PATH == 0, use ./build/apps/assets/image.int
* Also, you can buy it's steam game, The Fruit of Grisaia, https://store.steampowered.com/app/345610/The_Fruit_of_Grisaia   
* And then put English Steam version's image.int to ./build/apps/assets/image.int
* Then run 'make -f Makefile.msys2 test'

-------------

# ![icon](https://i.imgur.com/fgr54yA.png) FelineSystem2

An open source remake of the CatSystem2 visual novel engine.

## Demo

A makeshift demo of the current version can be [found here](https://fruit.toori.tech/).

![screenshot](https://i.imgur.com/den1WpN.png) 

## Controls

`Click`/`Scroll` - Advance text 

`Ctrl`/`Enter` - Advance text, hold to skip 

`SPACE` - Hide message window

`f` - Toggle fullscreen

`1-9` - Select choice

`Shift + Alt` + `1-9` - Quick save to slot `1-9`

`Shift` + `1-9` - Quick load from slot `1-9`

## Features

- Multi-platform (WASM, Windows SDL2)
- Raw KIF archive decryption
- HG-3 image decoding and caching
- Custom-built CatScene recursive-descent parser

## KIF Database Structure

FelineSystem2 implements a custom database of the game's KIF archives and assets, stored as a binary file.

### Archive Table

|       Data Type | Value       | Description                                                                |
| --------------: | :---------- | :------------------------------------------------------------------------- |
|     `char[len]` | ArchiveName | NULL-terminated filename of the KIF archive                                |
|        `uint32` | EntryCount  | Number of entries in archive                                               |
| `unsigned char` | IsEncrypted | `0x01` if archive is encrypted, `0x00` otherwise                           |
|       `byte[4]` | FileKey     | Blowfish key for decrypting entries (Only exists if IsEncrypted is `0x01`) |
|          `0x00` | TableEnd    | Signifies end of table                                                     |

### Archive Item Entry

|   Data Type | Value    | Description                           |
| ----------: | :------- | :------------------------------------ |
| `char[len]` | FileName | NULL-terminated deobfuscated filename |
|    `uint32` | Offset   | The offset to the entry's data        |
|    `uint32` | Length   | The length of the entry's data        |

## Notes

### Parser

- If statements must contain a whitespace after the closing parenthesis of the condition
  - `if (#300==0) #(950+#300)=512`
- Operators follow C-Style left-to-right precedence and associativity
- Integers and strings are the only data types that exist
  - `#300=0`
  - `str 50 bg02`
- Variable names can only be integers
- Variable names can be dynamically evaluated
  - `#(950+#300)=512`

### Script

- `blend` argument specifies the alpha value that the image will be displayed at 
  - `cg 0 blend 255` will display a completely opaque CG while `cg 0 blend 0` will display a completely transparent CG
- `rdraw` command after an image specifies the duration to fade to the target opacity
  - `rdraw 30` will take `30` frames to fade the image from alpha `0` to the target alpha (e.g. `255` by default)
  - Units are likely in frames at `60`fps (`0.0167s/frame`) regardless of the game's refresh rate setting
  - An `rdraw` command will apply to all images within a script block (from a user input to the next `wait` command)
- `wait` command without arguments will block until any time-based command completes
  - `wait` after a `rdraw 30` command will wait for the `30` frames taken to completely fade in the images before proceeding to the next command
- `wait` with arguments behaves differently from standalone `wait`
  - `wait 60` will block for `60` frames before proceeding to the next command
  - `wait 60` will not be aware of any time-based commands like `rdraw` and will not block until `rdraw` completes
  - `wait` is sometimes used along with `wait 60` consecutively
- `cg 0 attr 1 (70+0) (80+0)`
- `cg 0 attr 2 (75+0) (85+0)`
  - Assigns the `BaseX`, `BaseY` values of the specified image `cg 0` to the variables `#(75+0)` and `#(85+0)` respectively

## Special Thanks

- [Trigger](https://github.com/trigger-segfault) for creating such an [amazingly comprehensive knowledgebase](https://github.com/trigger-segfault/TriggersTools.CatSystem2/wiki) of the CS2 engine
- [asmodean](http://asmodean.reverse.net/pages/exkifint.html) for being a pioneer in reversing the CS2 engine
- [Dodder](http://www.doddlercon.com/main/) for [Hacking the Grisaia](http://www.doddlercon.com/main/?p=171) for localization
- [koestl](https://twitter.com/koestl) for his impeccable translations and contributions to localization
