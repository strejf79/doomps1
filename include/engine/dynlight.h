/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Capped dynamic vertex lights — secondary FX only (≤ MAX_DYN_LIGHTS).
 * Static sector/vertex bake remains primary lighting.
 */
#ifndef ENGINE_DYNLIGHT_H
#define ENGINE_DYNLIGHT_H

#include "engine/types.h"
#include "engine/world.h"

#define MAX_DYN_LIGHTS 4

typedef struct DynLight {
	bool active;
	i16 x, z;     /* world XZ */
	i16 radius;
	u8  r, g, b;  /* tint bump (added into vertex light) */
	u8  life;     /* ticks remaining */
} DynLight;

typedef struct DynLightWorld {
	DynLight lights[MAX_DYN_LIGHTS];
} DynLightWorld;

void dynlight_init(DynLightWorld *dl);
void dynlight_tick(DynLightWorld *dl);

/* Spawn helpers — silent no-op if pool full. */
void dynlight_muzzle(DynLightWorld *dl, i16 x, i16 z);
void dynlight_explosion(DynLightWorld *dl, i16 x, i16 z);

/* Additive RGB bump into baked vertex light; identity when pool idle. */
Rgb8 dynlight_apply(const DynLightWorld *dl, Rgb8 baked, i16 x, i16 z);

/* Global pointer set by main so render / weapons can tint without threading dl. */
void dynlight_set_active(DynLightWorld *dl);
DynLightWorld *dynlight_get_active(void);

#endif /* ENGINE_DYNLIGHT_H */
