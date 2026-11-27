#pragma once

#ifndef ASMODEAN_DLL_H
#define ASMODEAN_DLL_H

#if defined(__MINGW32__)
#define ASMODEAN_API extern "C" __declspec(dllexport)
#else
#define ASMODEAN_API extern "C"
#endif

#if 0
//only for 32bit
typedef unsigned char        byte;
typedef   signed short      int16;
typedef unsigned short     uint16;
typedef   signed long       int32;
typedef unsigned long      uint32;
typedef   signed long long  int64;
typedef unsigned long long uint64;
#else
#include <stdint.h>
typedef uint8_t   byte;
typedef int16_t   int16;
typedef uint16_t  uint16;
typedef int32_t   int32;
typedef uint32_t  uint32;
typedef int64_t   int64;
typedef uint64_t  uint64;
#endif


#endif /* ASMODEAN_DLL_H */
