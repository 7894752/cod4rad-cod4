/* Shared lightmap state. */
#ifndef LIGHTING_GLOBALS_H
#define LIGHTING_GLOBALS_H

#include "lighting_public.h"

struct LightingGlobals
{
    void (*usefulSampleCallback)( LightingSample *, int );
    void (*sampleCoordCallback)( int, int, int, int );
    void (*wholeLightmapCallback)( LightingSample *, int, int );
    int numPointLightsPlusTwo;
    int lmapCount;
    LightingSample *lmapDefs;
    int totalSampleCount;
    int usefulSampleCount;
    LightingSampleVars *sampleVars;
    float *skyInfluenceArray;
    unsigned int basisDirCount;
    float (*basisDirs)[3];
    int threadLastSuppressed[4];
    int suppressedRangeCount;
    SuppressedSampleRange *suppressedRanges;
};

extern LightingGlobals lightingGlob;

#endif
