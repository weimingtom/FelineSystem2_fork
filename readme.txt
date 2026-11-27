msys2

MINGW64.exe
$ pacman -Sy
$ pacman -S make
$ pacman -S mingw-w64-x86_64-make
$ pacman -S mingw-w64-x86_64-gcc
$ pacman -S mingw-w64-x86_64-SDL2_mixer 
$ pacman -S mingw-w64-x86_64-SDL2_ttf
$ pacman -S mingw-w64-x86_64-gdb

$ make

 ------------------

make -f Makefile.msys2 clean
make -f Makefile.msys2 -j8
make -f Makefile.msys2 test
make -f Makefile.msys2 debug



=============
xubuntu 20.04 64bit

make clean
make -j8
make test
make debug



