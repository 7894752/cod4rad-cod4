# Optimizer pragmas

All of `cod4rad` is compiled with the same command-line flags (`/O2 /Ob2 /Oy- /GF- /Gy- /MT /GS-`). Two source files change the
optimizer settings from inside the file, because the original object file did too. Everything else comes from the command line.

## `#pragma optimize( "p", on )` in `com_math.cpp`

Consistent floating-point precision. This pragma is part of the published Quake III math sources that the engine math code descends
from, and it sits at the top of the file as it does there.

## The `BoxOnPlaneSide` region in `com_math.cpp`

The original `com_math.obj` was compiled with three different optimizer states, in this order of addresses:

1. Ordinary functions compiled with `/O2 /Oy-` (standard `push ebp` frames). This covers everything up to and including
   `ProjectPointOnPlane`.
2. `BoxOnPlaneSide`, a 604-byte function. Its body has unoptimized branch code: the check `if ( alwaysfails ) {} else Assert(...)`
   becomes `cmp`, `je +2`, `jmp`, where `/O2` would fold it into a single `jne` and produce a 601-byte function.
3. About 26 functions from `IsPosInsideArc` to `ClosestPointOnConicSectionOfSphereToPoint`, compiled with frame pointer omission
   (`/Oy`), so they have no `push ebp; mov ebp, esp` prologue. The rest of the file returns to `/Oy-`.

The source reproduces this with three pragma lines:

| Placement | Pragma |
| --- | --- |
| Immediately before `BoxOnPlaneSide` | `#pragma optimize( "", off )` |
| Immediately after `BoxOnPlaneSide` | `#pragma optimize( "gty", on )` |
| After `ClosestPointOnConicSectionOfSphereToPoint` | `#pragma optimize( "", on )` |

### Why each one is needed

| Configuration | Result |
| --- | --- |
| No pragmas | `BoxOnPlaneSide` is 601 bytes with a `jne`, and none of the 26 frame-pointer-free functions match. |
| `"y", on` after `BoxOnPlaneSide` | 24 of the 26 functions match, but eleven earlier functions that use standard frames change, because the setting is never closed. |
| `"", off` and `"", on` only | `BoxOnPlaneSide` matches, but the 26 functions are still compiled with frame pointers. |
| `"", off`, `"y", on` | Same as above for the 26 functions, and the eleven frame functions change. |
| `"", off`, `"gty", on`, `"", on` (the set used) | Everything matches. |

The closing `"", on` is required because without it eleven functions that follow the region lose their standard frames. Evidence for
the three-state layout comes from the symbol maps of other builds of the same engine, which show one `com_math` object holding all of
these functions.

## Other pragmas

- `common/cmdlib.h` uses `#pragma intrinsic( memset, memcpy )`, as in the Quake III tool sources.
- `#pragma warning( disable: 4035 )` is used where a naked function has no visible return value.
