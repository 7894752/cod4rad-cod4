# cod4rad — Call of Duty 4: Modern Warfare Light Compiler (Byte-Identical Source)

Source reconstruction of `cod4rad.exe` (Call of Duty 4: Modern Warfare PC Mod Tools, 2007), compiling with Microsoft Visual C++ 2005 SP1 (`14.00.50727.762`) to the exact bytes of the original executable (after the documented PE build stamps).

No game assets, no original executable, and no Microsoft toolchain binaries are distributed with this source tree. The build and verification scripts treat PE images strictly as data and never execute any reference or produced binary.

This is a separate reconstruction of the 32-bit `cod4rad.exe`. It is not shared with, and does not come from the same source tree as, the 64-bit `cod4rad64.exe`.

## Status

- **Whole-program byte-identical**:
  - Size: `733,184` bytes (`0xB3000`)
  - SHA-256: `9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7`
  - Unstamped link output (`link/cod4rad.exe`) matches the original binary with **0 differing bytes outside PE build-stamp fields** (`IDENTICAL (stamps only)`).
  - Stamped copy (`link/cod4rad_stamped.exe`) reproduces the exact literal SHA-256 `9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7` (0 total differing bytes). Code, `.rdata`, `.data`/`.bss`, imports, Rich header, and all 14 `/OPT:ICF` groups come strictly from ordinary compilation and linking; zero code or data bytes are ever patched.
- **Function level**:
  - **1,645 of 1,645** functions outside the C runtime (`346,135` bytes) match the original byte for byte.
  - The remaining 599 of the 2,244 functions in the image are VC8 SP1 `LIBCMT` runtime routines and assembly labels linked directly from `libcmt.lib`.
- **Source quality**:
  - **0** compiler warnings across all 77 translation units and **0** linker warnings.
  - The original pragmas, the `volatile` engine fields confirmed by Infinity Ward debug symbols, the x86 inline assembly and the Quake III macros are listed with their reasons in `standards_exceptions.json`.

## Requirements

- Windows and Python 3 (standard library only for `tools/build.py`).
- Microsoft Visual C++ 2005 SP1 (`VC8 SP1`, version `14.00.50727.762`), SHA-256 pinned:
  - `Vc7/bin/cl.exe`: `71c93ca5bddc9b2816d0e053cac2b952f926f6b9321fab6b1ab6e8603621324c`
  - `Vc7/bin/link.exe`: `16beda175e8e83f45187c0cd18eed06d0ec26a401d0bbc3544074c57eeebaff5`
  - VC8 SP1 headers and static CRT (`Vc7/lib/libcmt.lib`).
- Microsoft Platform SDK for Windows Server 2003 R2 (March 2006) headers and import libraries (`winmm.lib`, `kernel32.lib`, `user32.lib`, `gdi32.lib`).

## Official Clean Build

Run the single clean build, stamp, and verification command:

```bat
python -I -B tools\build.py --clean
```

To build into a specific empty folder under `build/`:

```bat
python -I -B tools\build.py --out build\clean_run
```

Toolchain locations (command-line option, environment variable, default):
- `--vc <path>` / `COD4RAD_VC_DIR` / `external\vc7` — VC8 SP1 `Vc7` directory
- `--sdk <path>` / `COD4RAD_PSDK_DIR` / `external\platformsdk` — Platform SDK 2003 R2 directory
- `--ref <path>` / `COD4RAD_REFERENCE` / `..\reference\original\bin\cod4rad.exe` — optional path to original `cod4rad.exe` for direct stamp-only byte comparison (if omitted or absent, SHA-256 verification against `9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7` still runs)
- `--jobs <1..3>` — parallel compiler workers (default `3`)
- `--show-warnings` — print compiler warning lines if any occur

### What `tools/build.py` Does

1. Verifies the SHA-256 digests of `cl.exe` and `link.exe`.
2. Ensures the output directory is completely empty (refuses stale objects unless `--clean` is explicitly specified on a path under `build/`).
3. Snapshots every file under `src/` before and after compilation to guarantee a header-closed build.
4. Compiles all **77** translation units listed in `tools/build_profile.json` from `src/` using the recorded VC8 SP1 flags (`/nologo /c /O2 /Ob2 /Oy- /GF- /Gy- /MT /GS- /Zi /DWIN32 /DNDEBUG /D_CONSOLE /GL-`, plus per-TU `/TP`/`/TC`, `/EHsc`, and `/Oy` where evidenced).
5. Links `link/cod4rad.exe` normally with VC8 SP1 `link.exe`:
   ```
   /nologo /INCREMENTAL:NO /MACHINE:X86 /BASE:0x400000 /DEBUG /OPT:REF,ICF
   /SUBSYSTEM:CONSOLE,4.00 /STACK:2097152,4096 /FILEALIGN:4096 /TSAWARE:NO
   /MANIFEST:NO /LARGEADDRESSAWARE /FIXED
   /PDBALTPATH:C:\trees\cod3\cod3src\cod2rad\Release\cod2rad.pdb
   @objects.rsp winmm.lib kernel32.lib user32.lib gdi32.lib
   ```
6. Writes `link/cod4rad_stamped.exe` by restoring **only** the documented PE build-stamp fields and asserting that no byte outside those fields changed:
   - COFF Header `TimeDateStamp`: `0x46AFCD27` (offset `0xE0`, 4 bytes)
   - PE Optional Header `CheckSum`: `0x00000000` (offset `0x130`, 4 bytes)
   - Debug Directory `TimeDateStamp`: `0x46AFCD27` (offset `0x72214`, 4 bytes)
   - CodeView `RSDS` GUID + Age: `e2cb703467d9e94c932780cc96ae2770`, age `1` (offset `0xA8DBC`, 20 bytes)
7. Verifies literal stamped SHA-256 `9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7`, compares unstamped `link/cod4rad.exe` against the reference image if present (`IDENTICAL (stamps only)`), and writes `BUILD_RECEIPT.json`.

## Source Layout

```
src/
  cod2rad/       Light compiler core (radiosity, lighting, lightgrid, lightmap bleed,
                 geometry/BSP tracing, harmonics, model collision, map I/O, poly2d,
                 polyfile, cmdline, threads, print, md4)
  cod2map/       Shared map-compiler AABB tree builder and raw material loader
  common/        BSP file I/O, mathlib, polylib, brush_edges, targetplatform, shared headers
  libs/
    cmdlib/      Command-line, path, and filesystem helpers
    zlib/        Third-party zlib 1.1.4 and minizip (unzip/ioapi)
  src/           Shared engine subsystems linked into cod4rad:
    gfx_d3d/     Raw image decoding, wavelet decompression, light defs, XSurface loading
    physics/     Physics preset loader and third-party ODE 0.50 (ode/src/)
    qcommon/     Collision box tracing and BSP format headers
    script/      Script string list and memory tree
    spu/         String-access compatibility inline
    universal/   Math, packing, convex hull, linear mapping, files, memory, dvars,
                 parser, shared utilities, assertion handler
    win32/       Win32 platform file/directory utilities
    xanim/       DObj and XModel loading, collision, and skeletal utilities
tools/
  build.py             One-command clean build, stamp, and verification script
  build_profile.json   Translation units, per-unit compiler flags, and link optimization setting
docs/
  DEAD_CODE.md         Unreferenced functions reconstructed to match the original image
  PRAGMAS.md           The optimizer pragmas in com_math.cpp and why they are needed
standards_exceptions.json  Documented source-style exceptions with evidence
THIRD_PARTY_NOTICES.md     Licences and alterations of third-party code (zlib, minizip, ODE, id Software)
```

## Notes on Reconstructions and Exceptions

- **Optimizer pragmas**: `src/universal/com_math.cpp` uses the published Quake III `#pragma optimize("p", on)` and a minimal three-pragma boundary around `BoxOnPlaneSide` and its following FPO region (`docs/PRAGMAS.md`).
- **Inline assembly and `volatile` qualifiers**: Every `__asm` block (`common/q_round.h`, `src/universal/assertive.cpp`, `com_math.cpp`, `com_math.h`, `com_math_trig.h`, `com_shared.cpp`) and `volatile` field (`cod2rad/threads.h`, `threads.cpp`, `scr_stringlist.cpp`, `com_files.cpp`, `dobj.h`, `xanim_public.h`) is either Win32 `Interlocked*` / published Quake III / CoD-lineage x86 assembly or confirmed directly in original Infinity Ward / Treyarch debug symbols (`standards_exceptions.json`).
- **Dead-code reconstructions**: Unreferenced standalone functions retained solely to reproduce complete unreferenced regions of the original `.text` section are explicitly marked with `/* Dead-code reconstruction: <name>. ... */` in source and described in `docs/DEAD_CODE.md`.
- **Line numbers**: Original assertion `__LINE__` values are preserved via `#line` directives rather than artificial blank-line padding.

## License

See `COPYING` and `THIRD_PARTY_NOTICES.md`.

## Credits

- Reconstruction by Jane.
- Published by Rose.
