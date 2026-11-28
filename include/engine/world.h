/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Sector / portal world + collision + static light schema.
 */
#ifndef ENGINE_WORLD_H
#define ENGINE_WORLD_H

#include "engine/types.h"

typedef struct Rgb8 {
	u8 r, g, b;
} Rgb8;

#define WALL_FLAG_DOOR 0x01
/* bits 1-2: FreeDoom wall atlas tile 0..3 (see assets/tex/wall_atlas.txt) */
#define WALL_TEX_SHIFT 1
#define WALL_TEX_MASK  0x06
#define WALL_TEX_ID(flags) (((flags) & WALL_TEX_MASK) >> WALL_TEX_SHIFT)
#define WALL_FLAG_LIFT 0x08 /* use-trigger for tagged elevator / platform */

#define FLAT_NONE 0xFF /* sector flat_floor / flat_ceil: solid G4 fallback */

typedef struct Wall {
	i16 x0, z0;
	i16 x1, z1;
	i16 portal_to;
	u8  ar, ag, ab;
	u8  flags;
} Wall;

typedef struct Sector {
	i16 floor_y;
	i16 ceil_y;
	u8  color_id;
	u8  brightness;
	Rgb8 light;
	u8  lod; /* 0 full, 1 far LOD */
	u8  flat_floor; /* atlas tile 0..3, or FLAT_NONE */
	u8  flat_ceil;
	u8  elev; /* 1 = lift / platform sector */
	i16 min_x, max_x;
	i16 min_z, max_z;
	u16 wall_begin;
	u16 wall_count;
} Sector;

typedef struct World {
	Sector *sectors;
	Wall   *walls;
	u16 sector_count;
	u16 wall_count;
} World;

void world_init_tworoom(World *out);
i16 world_find_sector(const World *w, i32 x, i32 z);
u16 world_portal_flood(const World *w, i16 cam_sector, i16 *vis, u16 vis_cap);
void world_move_cylinder(
	const World *w, i16 *sector, i32 *x, i32 *z, i32 dx, i32 dz, i32 radius
);
Rgb8 world_vert_light(const World *w, i16 sector, i16 x, i16 z);
Rgb8 world_shade(Rgb8 albedo, Rgb8 light);

#endif /* ENGINE_WORLD_H */
