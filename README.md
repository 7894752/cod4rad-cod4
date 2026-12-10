# cod4rad — Call of Duty 4: Modern Warfare Light Compiler (Byte-Identical Source)

Compiles with Visual C++ 2005 SP1 (8.0) to the exact bytes of the original `cod4rad.exe`, with the metadata stamp described below.

A source reconstruction of `cod4rad.exe`, the 32-bit light compiler (radiosity, lighting, light grid, lightmap bleed, geometry and BSP
tracing, harmonics and model collision) that shipped with the Call of Duty 4: Modern Warfare mod tools (linked 2007-08-01). The
source is written so that Microsoft Visual C++ 2005 SP1 reproduces the original machine code and layout. The 64-bit `cod4rad64.exe`
is a separate reconstruction in its own repository.

This project is not affiliated with or endorsed by Activision, Infinity Ward, id Software, ZeniMax or Microsoft.
"Call of Duty" and "Quake" are trademarks of their respective owners and are used here only to describe what the code is.
No game data, no original binary and no Microsoft software is part of this repository.

## Status

- **1,645 of 1,645** project functions (346,135 bytes) compile to the same bytes and relocations as the original, checked one by one.
  The other 599 of the 2,244 functions in the image are VC8 SP1 `LIBCMT` runtime routines linked from `libcmt.lib`.
- The program links normally; the unstamped link output differs from the original only in the PE build-stamp fields. The build
  writes a separate copy with the recorded link timestamp, debug timestamp, CodeView GUID and age restored. That copy is
  **byte-identical** to the original: 733,184 bytes, SHA-256 `9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7`.
  Code, data, imports, the Rich header and all 14 `/OPT:ICF` groups come from compilation and linking.
- All 77 translation units compile with 0 compiler warnings, and the link gives 0 linker warnings.
- Byte identity proves the compiled image, not the source text: where several spellings compile to the same bytes, the choice among
  them is not evidence about the original.

Details: [docs/DEAD_CODE.md](docs/DEAD_CODE.md) (reconstructed unreferenced functions) and [docs/PRAGMAS.md](docs/PRAGMAS.md) (the
optimizer pragmas of `com_math.cpp`). The original pragmas, the `volatile` engine fields confirmed by Infinity Ward debug symbols,
the x86 inline assembly and the Quake III macros are listed with their reasons in `standards_exceptions.json`. Original assertion
line numbers are kept with `#line` directives, not by padding.

## Requirements

- Windows and Python 3 (standard library only).
- Visual C++ 2005 SP1 (`14.00.50727.762`), SHA-256 pinned: `Vc7/bin/cl.exe`
  `71c93ca5bddc9b2816d0e053cac2b952f926f6b9321fab6b1ab6e8603621324c`, `Vc7/bin/link.exe`
  `16beda175e8e83f45187c0cd18eed06d0ec26a401d0bbc3544074c57eeebaff5`, with its headers and static CRT (`Vc7/lib/libcmt.lib`).
- Microsoft Platform SDK for Windows Server 2003 R2 (March 2006): headers and import libraries (`winmm.lib`, `kernel32.lib`,
  `user32.lib`, `gdi32.lib`).

## Build

```bat
python -I -B tools\build.py --vc <Vc7 folder> --sdk <Platform SDK folder> --clean
```

The folders can also be given as `COD4RAD_VC_DIR` and `COD4RAD_PSDK_DIR` (defaults `external\vc7` and `external\platformsdk`).
`--ref <path>` or `COD4RAD_REFERENCE` names your own copy of the original `cod4rad.exe` for a direct comparison; without it the
SHA-256 check still runs. `--out build\<name>` builds into an empty folder under `build/`, `--jobs <1..3>` sets the number of
parallel compiler runs and `--show-warnings` prints compiler warnings.

The build verifies the hashes of `cl.exe` and `link.exe`, compiles the 77 translation units listed in `tools/build_profile.json` with
their recorded flags (`/nologo /c /O2 /Ob2 /Oy- /GF- /Gy- /MT /GS- /Zi /DWIN32 /DNDEBUG /D_CONSOLE /GL-`, plus `/TP` or `/TC`,
`/EHsc` and `/Oy` per unit), checks that no file under `src/` changed during the compile, and links `link/cod4rad.exe`:

```
/nologo /INCREMENTAL:NO /MACHINE:X86 /BASE:0x400000 /DEBUG /OPT:REF,ICF /SUBSYSTEM:CONSOLE,4.00 /STACK:2097152,4096
/FILEALIGN:4096 /TSAWARE:NO /MANIFEST:NO /LARGEADDRESSAWARE /FIXED /PDBALTPATH:C:\trees\cod3\cod3src\cod2rad\Release\cod2rad.pdb
@objects.rsp winmm.lib kernel32.lib user32.lib gdi32.lib
```

It then writes `link/cod4rad_stamped.exe`, restoring only the COFF `TimeDateStamp` (`0x46AFCD27`), the PE `CheckSum` (`0`), the debug
directory `TimeDateStamp` (`0x46AFCD27`) and the CodeView `RSDS` GUID and age (`e2cb703467d9e94c932780cc96ae2770`, age `1`), asserts
that no other byte changed, checks the SHA-256 and writes `BUILD_RECEIPT.json`. It never runs the resulting program.

## Binaries

This repository contains no executables. The program it rebuilds is the original `cod4rad.exe` from the Call of Duty 4 mod tools;
if you just need the tool, use the official mod tools.

## How the match is established

Each function is compiled with the original compiler and measured flags. Its instruction bytes, relocation targets, jump tables and
C++ exception-handling contributions must agree with the original. The complete linked image is then compared byte for byte,
including headers, data, imports and padding. The per-function checks used private tooling; the standalone build needs only the
source in `src/` and the profile in `tools/build_profile.json`. Where several spellings give identical bytes, the choice among them
is not evidence about the original source.

## Repository layout

```
src/        the reconstruction (cod2rad/ the light compiler, cod2map/ AABB tree and raw material loader, common/ BSP file I/O,
            mathlib, polylib, libs/ cmdlib and zlib 1.1.4 with minizip, src/ engine code: gfx_d3d, physics with the ODE subset,
            qcommon, script, spu, universal, win32, xanim)
tools/      build.py, build_profile.json (units, per-unit flags, link settings)
docs/       DEAD_CODE.md, PRAGMAS.md
COPYING     GPLv3 with id Software's additional terms
THIRD_PARTY_NOTICES.md
standards_exceptions.json   source-style exceptions with their evidence
```

## License

GPL-3.0-or-later with the additional terms id Software applied to its Wolfenstein source releases: see [COPYING](COPYING). Files that
carry id Software's original Quake III Arena header keep it (GPL version 2 or, at your option, any later version), which is used
here under version 3. Third-party code (zlib, minizip, the Open Dynamics Engine subset) is under its own terms: see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Credits

- Reconstruction by Jane.
- Published by Rose.

Evidence and sources:

- id Software: Quake III Arena and the Return to Castle Wolfenstein and Wolfenstein: Enemy Territory source releases, the base of
  the engine family.
- Jean-loup Gailly and Mark Adler (zlib 1.1.4), Gilles Vollant (minizip), Russell L. Smith (Open Dynamics Engine).
- Function and variable names come from strings in the binary, the published sources above and the symbol tables, link maps and
  debug information of other builds of the same game family, wherever the compiled image agrees; the rest are descriptive.

## Ports

This repository is the byte-identical reference build and stays that way. Ports to x64, to modern compilers or to other
platforms are welcome as forks; the hope is that someone takes this on.
