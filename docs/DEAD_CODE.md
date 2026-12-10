# Dead-code reconstructions

The original `cod4rad.exe` contains functions that nothing calls. Examples are helpers that are only used through inlined copies, debug
dump routines, small compatibility wrappers, and byte-for-byte duplicate functions left in the image by the linker. Because the goal
is an executable that is identical byte for byte, these unreferenced bodies have to exist in the source too, or the image would be
smaller and every following address would move.

Each such function in `src/` carries a comment that starts with `Dead-code reconstruction`. These functions are reconstructed from the
machine code. They are not original source, and the original names of most of them are not known.

## What is and is not claimed

- The body is written the natural way, in the style of the surrounding code, and compiles to exactly the bytes found in the image.
- The name is a descriptive choice that fits what the code does. Where several unreferenced copies have the same bytes (for example
  the one-byte empty release helpers or the byte-order wrappers), the assignment of a name to one particular address is arbitrary.
  Only the set of copies is real.
- Nothing calls these functions, so they never change the behaviour of the tool. If a change ever makes the compiler emit a call to
  one of them, it is no longer dead and has to be checked like any other function.
- When the compiler inlines a helper into its live callers, those callers are ordinary reconstructed code. Only the separate
  out-of-line copy that remains in the image is marked as a dead-code reconstruction.

## Kinds of dead code

| Kind | Examples | Why it exists in the image |
| --- | --- | --- |
| Byte-order wrappers | `LittleShort`, `LittleFloatRead`, `LittleFloatWrite` and their `_Util` twins | Standalone copies of tiny wrappers whose uses were all inlined. Each class has identical bytes. |
| Geometry helpers | `AabbCorner`, `GetLitTrianglePlane`, `GetTriangleSplitCost`, `GridBsp_AddLink`, `TracePointThroughWorld`, `GridSamplePointToWorld` | Helpers of the light tracing and light grid code that are inlined everywhere they are used. |
| BSP and entity helpers | `KeyExistsInPairs`, `RemoveKey`, `RemoveKeyFromPairs`, `IntForKey`, `FreeEPairs`, `LoadReflectionProbes`, `UnparseEntitiesWithOrigins` | Parts of the shared BSP and entity library that this tool does not use. |
| Command line and option dumps | `SetFastOptions`, `SetExtraOptions`, `DumpIntOption`, `DumpFloatOption`, `DumpBoolOption` | Option handling and diagnostics that the retail build never calls. |
| Lighting and lightmap helpers | `EncodeNormalComponent`, `EncodeGammaCorrectedFloatInByte`, `Lmap_GetBleedWeight`, `GetLightingApproximation`, `EmitLightGridEntry` | Standalone copies of encoders and evaluators that were inlined into their callers. |
| Engine library leftovers | `Com_Memcmp`, `Com_Prefetch`, `FS_ShortOSFilePath`, `FS_MakeReadOnly`, `FS_ShiftedStrStr`, `Z_TryMallocInternal`, `Sys_StreamedRead`, `Sys_StreamSeek` | Unused parts of the shared engine code that is linked into every tool. |
| Empty helpers | Eight one-byte functions that only return | Release-build stubs, for example empty debug-print and tracking hooks. |
| Model and material helpers | `XModelFindData`, `XModelReplaceModel`, `MtlRaw_GetPrepassType`, `MtlRaw_FindTechnique`, `FindStaticModelCollisionMesh` | Lookups and replacement helpers whose callers are inlined or removed. |

## How to find them

Search the source for the marker:

```text
Dead-code reconstruction
```

Each marker comment states what the function does and why the image contains an unused copy.
