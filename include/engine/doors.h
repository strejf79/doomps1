/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Door + elevator / platform movers (pool-budgeted).
 */
#ifndef ENGINE_DOORS_H
#define ENGINE_DOORS_H

#include "engine/player.h"
#include "engine/types.h"
#include "engine/world.h"

#include <stdbool.h>

#define MAX_DOORS 16
#define MAX_ELEVATORS 8

typedef struct Door {
	bool active;
	bool open;
	u16 wall_index; /* in world.walls */
	i16 sector_a, sector_b;
	u16 timer;
} Door;

typedef struct Elevator {
	bool active;
	i16 sector;
	i16 floor_base; /* lowered resting Y (larger / less elevated) */
	i16 floor_high; /* raised Y (more negative) */
	i16 floor_cur;
	i16 ceil_base;  /* optional ceiling follow (0 delta = floor-only) */
	i16 ceil_delta; /* ceil_y - floor_y lock while moving */
	i8  dir; /* 1 up (more negative Y), -1 down, 0 idle */
	u16 wait;
} Elevator;

typedef struct MoverWorld {
	Door doors[MAX_DOORS];
	Elevator elevators[MAX_ELEVATORS];
	u16 door_count;
	u16 elev_count;
	/* Mutable wall portal overrides: -2 = use map, else forced portal_to */
	i16 wall_portal_override[512];
} MoverWorld;

void movers_init(MoverWorld *mw, World *world);
void movers_try_use(MoverWorld *mw, World *world, const Player *player);
void movers_tick(MoverWorld *mw, World *world);
/* Snap player eye height to current sector floor (call after movers_tick). */
void movers_ride_player(const World *world, Player *player);
i16 movers_effective_portal(const MoverWorld *mw, u16 wall_index, i16 map_portal);

#endif /* ENGINE_DOORS_H */
