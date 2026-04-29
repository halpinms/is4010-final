import random
import sys
import pygame
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import math
import json
import os

# ============================================================
# Mine Ascii (single-file)
# - FULLSCREEN
# - Terminal-style main menu w/ typewriter reveal + blinking cursor
# - 3 save slots
# - Fog of war (explored stays visible)
# - Fuel system powered by coal (tank capacity in intervals of 100)
# - Max inventory + upgrades
# - Reserve drop-off tile model: |``| (walkable, infinite storage)
# - Workshop upgrades: Drill, Fuel Tank, Engine (speed), Storage
# - RIGHT SIDE PANEL inventory/stats (no popup). TAB switches focus to panel.
# - HUD shows: Depth, Drill Lv, Fuel + Fuel bar (green->red)
# - SHIFT = discrete tile-to-tile (one key press = one tile). No SHIFT = continuous.
# - PRESS X to deposit at reserve (not hold)

# ----------------------------
# Config
# ----------------------------
WORLD_W = 128
WORLD_H_LAYERS = 144
SKY_LAYERS = 30
SURFACE_Y = SKY_LAYERS
WORLD_H = WORLD_H_LAYERS + SKY_LAYERS + 1

FPS = 60

BASE_STEPS_PER_SECOND = 12.0
BASE_STEP_COOLDOWN = 1.0 / BASE_STEPS_PER_SECOND

PANEL_W = 380
HUD_H = 62
PANEL_PAD = 12

# Colors
BG = (12, 12, 16)
FG = (235, 235, 235)
HUD = (180, 200, 255)
BORDER = (50, 55, 70)

TERM_BG = (0, 0, 0)
TERM_FG = (40, 255, 120)
TERM_DIM = (20, 160, 70)
TERM_WARN = (255, 80, 80)


# ----------------------------
# Audio
# ----------------------------
AUDIO_DIR = "audio"

TITLE_MUSIC_PATH = os.path.join(AUDIO_DIR, "title.wav")
GAME_MUSIC_PATH = os.path.join(AUDIO_DIR, "main.wav")
SHOP_MUSIC_PATH = os.path.join(AUDIO_DIR, "shop.wav")
START_GAME_SFX_PATH = os.path.join(AUDIO_DIR, "startgame.wav")

MUSIC_VOLUME = 0.45
SFX_VOLUME = 0.70

# ----------------------------
# Tiles / Tokens
# ----------------------------
TILE_EMPTY = "  "

# Materials / ores (chemical symbols)
TILE_DIRT = "*"
TILE_STONE = "0"
TILE_COAL = "C"
TILE_IRON = "Fe"
TILE_GOLD = "Au"
TILE_URANIUM = "U"
TILE_DIAMOND = "D"
TILE_COPPER = "Cu"
TILE_PHOS = "P"
FERTILIZER = "F"
ITEM_GRAIN = "G"
ITEM_ANIMAL_BYPRODUCT = "By"
ITEM_TOK = "Tk"

# Economy / Pricing
GRAIN_SELL_VALUE = 1
ANIMAL_BYPRODUCT_SELL_VALUE = 2

# Structures / surface (walkable, not mineable)
TILE_PLATFORM = "--"
TILE_DOOR = "[]"
TILE_ROOF = "=="
TILE_WALL = "||"
TILE_WORKSHOP = "W"
TILE_SHOP = "$"
TILE_BEDROCK = "##"
TILE_RESERVE = "|``|"
TILE_GRAIN_FARM = "#"
TILE_ANIMAL_FARM = "HH"

WALKABLE_TOKENS = {
    TILE_EMPTY, TILE_PLATFORM, TILE_DOOR, TILE_ROOF, TILE_WALL, TILE_WORKSHOP, TILE_SHOP, TILE_RESERVE, TILE_GRAIN_FARM, TILE_ANIMAL_FARM
}

RESOURCE_NAME = {
    TILE_DIRT: "Dirt",
    TILE_STONE: "Stone",
    TILE_COAL: "Coal",
    TILE_PHOS: "Phosphorus",
    TILE_COPPER: "Copper",
    TILE_IRON: "Iron",
    TILE_GOLD: "Gold",
    TILE_URANIUM: "Uranium",
    TILE_DIAMOND: "Diamond",
    FERTILIZER: "Fertilizer",
    ITEM_GRAIN: "Grain",
    ITEM_ANIMAL_BYPRODUCT: "Animal Byproduct",
    ITEM_TOK: "Tokens"
}

FONT_COLORS = {
    TILE_DIRT: (150, 110, 70),
    TILE_STONE: (110, 110, 125),
    TILE_COAL: (80, 80, 90),
    TILE_PHOS: (140, 255, 200),
    TILE_COPPER: (230, 140, 90),
    TILE_IRON: (210, 210, 220),
    TILE_GOLD: (255, 220, 100),
    TILE_URANIUM: (120, 255, 120),
    TILE_DIAMOND: (150, 230, 255),
    TILE_PLATFORM: (200, 200, 210),
    TILE_DOOR: (255, 255, 255),
    TILE_ROOF: (200, 200, 210),
    TILE_WALL: (200, 200, 210),
    TILE_WORKSHOP: (120, 255, 120),
    TILE_SHOP: (255, 230, 120),
    TILE_BEDROCK: (100, 100, 120),
    TILE_RESERVE: (210, 255, 180),
    TILE_GRAIN_FARM: (220, 220, 120),
    TILE_ANIMAL_FARM: (255, 190, 150),
}

HARDNESS = {
    TILE_DIRT: 0.15,
    TILE_STONE: 0.35,
    TILE_COAL: 0.25,
    TILE_PHOS: 0.30,
    TILE_COPPER: 0.30,
    TILE_IRON: 0.40,
    TILE_GOLD: 0.55,
    TILE_URANIUM: 0.70,
    TILE_DIAMOND: 0.90,
}

SPAWN_RANGES = {
    TILE_COAL: (16, 114),
    TILE_PHOS: (11, 94),
    TILE_COPPER: (26, 124),
    TILE_IRON: (27, 129),
    TILE_GOLD: (89, 119),
    TILE_URANIUM: (109, 136),
    TILE_DIAMOND: (121, 141),
}

# ============================================================
# Upgrade System
# ============================================================

MAX_LEVEL = 10
REGULAR_UPGRADE_MULT = 1.20
LEVEL_6_BONUS_MULT = REGULAR_UPGRADE_MULT ** 1.5
MAX_LEVEL_BONUS_MULT = REGULAR_UPGRADE_MULT ** 2.0

def apply_upgrade_multiplier(current_level: int) -> float:
    if current_level == 6:
        return LEVEL_6_BONUS_MULT
    if current_level == 9:
        return MAX_LEVEL_BONUS_MULT
    return REGULAR_UPGRADE_MULT

def can_afford(cost: dict, inv: dict) -> bool:
    return all(inv.get(k, 0) >= v for k, v in cost.items())

def fmt_cost(cost: dict) -> str:
    ordered_parts = []

    ordered_materials = [
        TILE_DIRT,
        TILE_PHOS,
        TILE_COAL,
        FERTILIZER,
        ITEM_GRAIN,
        ITEM_ANIMAL_BYPRODUCT,
        TILE_COPPER,
        TILE_IRON,
        TILE_GOLD,
        TILE_URANIUM,
        TILE_DIAMOND,
        
    ]

    for tile in ordered_materials:
        amt = cost.get(tile, 0)
        if amt:
            ordered_parts.append(f"{amt} {RESOURCE_NAME.get(tile, tile)}")

    return " + ".join(ordered_parts) if ordered_parts else "FREE"
    parts = []
    if cost.get(TILE_DIAMOND, 0): parts.append(f"{cost[TILE_DIAMOND]} Diamond")
    if cost.get(TILE_URANIUM, 0): parts.append(f"{cost[TILE_URANIUM]} Uranium")
    if cost.get(TILE_GOLD, 0): parts.append(f"{cost[TILE_GOLD]} Gold")
    if cost.get(TILE_IRON, 0): parts.append(f"{cost[TILE_IRON]} Iron")
    if cost.get(TILE_COPPER, 0): parts.append(f"{cost[TILE_COPPER]} Copper")
    return " + ".join(parts) if parts else "FREE"

DRILL_UPGRADE_COSTS = {
    1: {TILE_IRON: 25, TILE_COPPER: 10},
    2: {TILE_IRON: 35, TILE_COPPER: 10},
    3: {TILE_IRON: 45, TILE_COPPER: 10},
    4: {TILE_IRON: 65, TILE_COPPER: 20},
    5: {TILE_IRON: 75, TILE_COPPER: 20},
    6: {TILE_IRON: 85, TILE_COPPER: 20, TILE_DIAMOND: 1},
    7: {TILE_IRON: 85, TILE_COPPER: 20, TILE_DIAMOND: 2},
    8: {TILE_IRON: 85, TILE_COPPER: 20, TILE_DIAMOND: 3},
    9: {TILE_IRON: 85, TILE_COPPER: 20, TILE_DIAMOND: 4},
}

FUEL_UPGRADE_COSTS = {
    1: {TILE_COPPER: 6, TILE_IRON: 10},
    2: {TILE_COPPER: 8, TILE_IRON: 14},
    3: {TILE_COPPER: 10, TILE_IRON: 18},
    4: {TILE_COPPER: 12, TILE_IRON: 22},
    5: {TILE_COPPER: 14, TILE_IRON: 26},
    6: {TILE_COPPER: 16, TILE_IRON: 30},
    7: {TILE_COPPER: 18, TILE_IRON: 34},
    8: {TILE_COPPER: 20, TILE_IRON: 38},
    9: {TILE_COPPER: 22, TILE_IRON: 42},
}

ENGINE_UPGRADE_COSTS = {
    1: {TILE_COPPER: 8, TILE_IRON: 10},
    2: {TILE_COPPER: 10, TILE_IRON: 14},
    3: {TILE_COPPER: 12, TILE_IRON: 18, TILE_GOLD: 1},
    4: {TILE_COPPER: 14, TILE_IRON: 22, TILE_GOLD: 2},
    5: {TILE_COPPER: 16, TILE_IRON: 26, TILE_GOLD: 3},
    6: {TILE_COPPER: 18, TILE_IRON: 30, TILE_GOLD: 4},
    7: {TILE_COPPER: 20, TILE_IRON: 34, TILE_GOLD: 5},
    8: {TILE_COPPER: 22, TILE_IRON: 38, TILE_GOLD: 6},
    9: {TILE_COPPER: 24, TILE_IRON: 42, TILE_GOLD: 7},
}

STORAGE_UPGRADE_COSTS = DRILL_UPGRADE_COSTS.copy()

RESERVE_MAX_LEVEL = 10

RESERVE_CAPACITY_BY_LEVEL = {
    1: 250,
    2: 500,
    3: 750,
    4: 1250,
    5: 1500,
    6: 2000,
    7: 2250,
    8: 2750,
    9: 3000,
    10: 3500,
}

RESERVE_UPGRADE_COSTS = {
    1: {TILE_IRON: 10, TILE_COPPER: 10},
    2: {TILE_IRON: 20, TILE_COPPER: 20},
    3: {TILE_IRON: 30, TILE_COPPER: 30},
    4: {TILE_IRON: 40, TILE_COPPER: 40},
    5: {TILE_IRON: 50, TILE_COPPER: 50},
    6: {TILE_IRON: 60, TILE_COPPER: 60},
    7: {TILE_IRON: 70, TILE_COPPER: 70},
    8: {TILE_IRON: 80, TILE_COPPER: 80},
    9: {TILE_IRON: 90, TILE_COPPER: 90},
}


FERTILIZER_COST = {
    TILE_PHOS: 2, 
    TILE_DIRT: 1, 
    TILE_COAL: 1
}

GRAIN_FARM_COST = {
    FERTILIZER: 30,
    TILE_IRON: 30,
    TILE_COPPER: 30,
}

ANIMAL_FARM_COST = {
    TILE_DIRT: 30,
    TILE_IRON: 30,
    TILE_COPPER: 30,
    ITEM_GRAIN: 100,
}

GRAIN_FARM_TICK_SECONDS = 60.0
ANIMAL_FARM_BYP_TICK_SECONDS = 60.0
ANIMAL_FARM_GRAIN_CONSUME_SECONDS = 8.0
# ============================================================
# Input / Data classes
# ============================================================

DIRS = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
AIM_KEYS = {pygame.K_UP: "UP", pygame.K_DOWN: "DOWN", pygame.K_LEFT: "LEFT", pygame.K_RIGHT: "RIGHT"}
MOVE_KEYS = {pygame.K_w: "UP", pygame.K_s: "DOWN", pygame.K_a: "LEFT", pygame.K_d: "RIGHT"}

@dataclass
class Player:
    x: int
    y: int
    aim_dir: str = "RIGHT"
    side_dir: str = "RIGHT"

@dataclass
class MiningState:
    target: Tuple[int, int]
    tile: str
    progress: float = 0.0
    required: float = 0.0

# ============================================================
# Utility
# ============================================================

def clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))

def neighbors4(x: int, y: int) -> List[Tuple[int, int]]:
    return [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]

def neighbors8(x: int, y: int) -> List[Tuple[int, int]]:
    return [
        (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1),
        (x + 1, y + 1), (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)
    ]

def in_bounds(x: int, y: int) -> bool:
    return 0 <= x < WORLD_W and 0 <= y < WORLD_H

def dirt_probability(layer: int, dirt_extend: int = 7) -> float:
    adj = max(1, layer - dirt_extend)
    p = 0.90 * (2.71828 ** (-(adj - 1) / 4.0))
    return max(0.02, min(0.90, p))

def ore_depth_scale(y: int, y_lo: int, y_hi: int) -> float:
    if y_hi <= y_lo:
        return 1.0
    t = (y - y_lo) / (y_hi - y_lo)
    t = max(0.0, min(1.0, t))
    return 0.85 + 0.50 * t

def safe_load_sound(path: str) -> Optional[pygame.mixer.Sound]:
    try:
        if os.path.exists(path):
            return pygame.mixer.Sound(path)
    except pygame.error:
        pass
    return None


def play_music(path: str, current_music: Optional[str]) -> Optional[str]:
    if current_music == path:
        return current_music

    try:
        if os.path.exists(path):
            pygame.mixer.music.stop()
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(MUSIC_VOLUME)
            pygame.mixer.music.play(-1)
            return path
    except pygame.error:
        pass

    return current_music


def stop_music() -> None:
    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass

import math
from array import array

def make_sine_beep(freq=880, duration_ms=60, volume=0.4, sample_rate=44100):
    """Return a pygame.mixer.Sound containing a short sine beep."""
    n_samples = int(sample_rate * (duration_ms / 1000.0))
    buf = array("h")  # 16-bit signed

    # simple attack/decay to avoid click
    attack = int(0.01 * n_samples)
    decay = int(0.02 * n_samples)

    for i in range(n_samples):
        t = i / sample_rate
        sample = math.sin(2 * math.pi * freq * t)

        # envelope
        if i < attack:
            env = i / max(1, attack)
        elif i > n_samples - decay:
            env = (n_samples - i) / max(1, decay)
        else:
            env = 1.0

        val = int(32767 * volume * env * sample)
        buf.append(val)

    # mono; if your mixer is stereo, pygame will upmix automatically
    return pygame.mixer.Sound(buffer=buf.tobytes())

# ============================================================
# World generation
# ============================================================

def enforce_dirt_rules(world: List[List[str]], min_cluster: int = 3, passes: int = 2) -> None:
    for _ in range(passes):
        visited = set()

        for y in range(1, WORLD_H - 1):
            for x in range(WORLD_W):
                if world[y][x] != TILE_DIRT or (x, y) in visited:
                    continue

                stack = [(x, y)]
                comp = []
                visited.add((x, y))

                while stack:
                    cx, cy = stack.pop()
                    comp.append((cx, cy))
                    for nx, ny in neighbors4(cx, cy):
                        if in_bounds(nx, ny) and 1 <= ny < WORLD_H - 1:
                            if world[ny][nx] == TILE_DIRT and (nx, ny) not in visited:
                                visited.add((nx, ny))
                                stack.append((nx, ny))

                if len(comp) < min_cluster:
                    for cx, cy in comp:
                        world[cy][cx] = TILE_STONE

        to_stone = []
        for y in range(1, WORLD_H - 1):
            for x in range(WORLD_W):
                if world[y][x] != TILE_DIRT:
                    continue

                stoneish, total = 0, 0
                for nx, ny in neighbors8(x, y):
                    if not in_bounds(nx, ny):
                        continue
                    total += 1
                    if world[ny][nx] in (TILE_STONE, TILE_BEDROCK):
                        stoneish += 1

                if total > 0 and (stoneish / total) >= 0.75:
                    to_stone.append((x, y))

        for x, y in to_stone:
            world[y][x] = TILE_STONE

def add_stone_blobs_to_dirt_layer(
    rng: random.Random,
    world: List[List[str]],
    y_lo: int,
    y_hi: int,
    blob_count: int,
    size_min: int,
    size_max: int,
) -> None:
    for _ in range(blob_count):
        sx = rng.randint(0, WORLD_W - 1)
        sy = rng.randint(y_lo, y_hi)

        target_size = rng.randint(size_min, size_max)
        frontier = [(sx, sy)]
        visited = set()
        placed = 0

        while frontier and placed < target_size:
            x, y = frontier.pop(rng.randrange(len(frontier)))

            if (x, y) in visited:
                continue
            visited.add((x, y))

            if not in_bounds(x, y) or not (y_lo <= y <= y_hi):
                continue

            if world[y][x] == TILE_DIRT:
                world[y][x] = TILE_STONE
                placed += 1

            nbrs = neighbors4(x, y)
            rng.shuffle(nbrs)

            for nx, ny in nbrs:
                if in_bounds(nx, ny) and y_lo <= ny <= y_hi and (nx, ny) not in visited:
                    if rng.random() < 0.75:
                        frontier.append((nx, ny))

def pick_seed(rng: random.Random, y_lo: int, y_hi: int) -> Tuple[int, int]:
    y = rng.randint(y_lo, y_hi)
    x = rng.randint(0, WORLD_W - 1)
    return x, y

def grow_worm_vein(rng: random.Random, world: List[List[str]], ore: str, size: int, y_lo: int, y_hi: int) -> int:
    placed = 0
    x, y = pick_seed(rng, y_lo, y_hi)
    dx, dy = rng.choice(list(DIRS.values()))

    for _ in range(size):
        if not in_bounds(x, y) or not (y_lo <= y <= y_hi):
            x, y = pick_seed(rng, y_lo, y_hi)

        cur = world[y][x]
        if cur in (TILE_STONE, TILE_DIRT) or (rng.random() < 0.02 and cur in HARDNESS):
            if cur != ore:
                world[y][x] = ore
                placed += 1

        if rng.random() < 0.30:
            dx, dy = rng.choice(list(DIRS.values()))
        x += dx
        y += dy

    return placed

def grow_blob_vein(rng: random.Random, world: List[List[str]], ore: str, size: int, y_lo: int, y_hi: int) -> int:
    placed = 0
    sx, sy = pick_seed(rng, y_lo, y_hi)
    frontier = [(sx, sy)]
    visited = set()

    while frontier and placed < size:
        idx = int((rng.random() ** 1.8) * (len(frontier) - 1)) if len(frontier) > 1 else 0
        x, y = frontier.pop(idx)

        if (x, y) in visited:
            continue
        visited.add((x, y))

        if not in_bounds(x, y) or not (y_lo <= y <= y_hi):
            continue

        cur = world[y][x]
        if (cur in (TILE_STONE, TILE_DIRT) or (rng.random() < 0.015 and cur in HARDNESS)) and cur != ore:
            world[y][x] = ore
            placed += 1

        nbrs = neighbors4(x, y)
        rng.shuffle(nbrs)
        for nx, ny in nbrs:
            if in_bounds(nx, ny) and (y_lo <= ny <= y_hi) and (nx, ny) not in visited:
                if rng.random() < 0.85:
                    frontier.append((nx, ny))

    return placed

def place_ore_veins(
    rng: random.Random,
    world: List[List[str]],
    ore: str,
    y_lo: int,
    y_hi: int,
    target_pct: float,
    size_min: int,
    size_max: int,
    style: str,
    mix_blob_prob: float = 0.6,
) -> None:
    eligible = 0
    for y in range(y_lo, y_hi + 1):
        for x in range(WORLD_W):
            if world[y][x] in (TILE_STONE, TILE_DIRT):
                eligible += 1

    target_tiles = int(eligible * (target_pct / 100.0))
    if target_tiles <= 0:
        return

    placed_total, attempts = 0, 0
    max_attempts = max(400, target_tiles * 7)

    while placed_total < target_tiles and attempts < max_attempts:
        attempts += 1
        sx, sy = pick_seed(rng, y_lo, y_hi)
        if world[sy][sx] not in (TILE_STONE, TILE_DIRT) and rng.random() < 0.85:
            continue

        scale = ore_depth_scale(sy, y_lo, y_hi)
        vein_size = max(1, int(round(rng.randint(size_min, size_max) * scale)))

        chosen = style
        if style == "mix":
            chosen = "blob" if rng.random() < mix_blob_prob else "worm"

        placed = (
            grow_worm_vein(rng, world, ore, vein_size, y_lo, y_hi)
            if chosen == "worm"
            else grow_blob_vein(rng, world, ore, vein_size, y_lo, y_hi)
        )
        placed_total += placed

def build_base_row(width: int) -> List[str]:
    row = [TILE_EMPTY for _ in range(width)]
    start = width // 3
    end = start + width // 3

    for x in range(start, end):
        row[x] = TILE_PLATFORM

    door_x = (start + end) // 2
    row[door_x] = TILE_DOOR

    if door_x + 3 < end:
        row[door_x + 3] = TILE_WORKSHOP
    if door_x - 3 >= start:
        row[door_x - 3] = TILE_RESERVE
    if door_x + 6 < end:
        row[door_x + 6] = TILE_SHOP

    return row

def carve_room(world: List[List[str]], x0: int, y0: int, w: int, h: int):
    x1 = x0 + w - 1
    y1 = y0 + h - 1
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if not in_bounds(x, y):
                continue
            if x == x0 or x == x1 or y == y0 or y == y1:
                world[y][x] = TILE_STONE
            else:
                world[y][x] = TILE_EMPTY


def generate_world(seed: Optional[int] = None, dirt_extend: int = 7) -> Tuple[List[List[str]], dict]:
    rng = random.Random(seed)
    world: List[List[str]] = []

    # Real sky rows above the surface
    for _ in range(SKY_LAYERS):
        world.append([TILE_EMPTY for _ in range(WORLD_W)])

    # Surface/base row
    world.append(build_base_row(WORLD_W))

    # Underground layers
    for y in range(1, WORLD_H_LAYERS + 1):
        depth = y

        if depth <= 16:
            # mostly dirt; stone will be added later as blobs
            row = [TILE_DIRT for _ in range(WORLD_W)]
        else:
            # transition region into normal dirt/stone decay
            p_dirt = dirt_probability(depth - 16, dirt_extend=dirt_extend)
            row = [TILE_DIRT if rng.random() < p_dirt else TILE_STONE for _ in range(WORLD_W)]

        world.append(row)

    #Stone Blobs
    add_stone_blobs_to_dirt_layer(
        rng=rng,
        world=world,
        y_lo=SURFACE_Y + 4,
        y_hi=SURFACE_Y + 16,
        blob_count=31,
        size_min=6,
        size_max=28,
)

    # Bedrock row
    for x in range(WORLD_W):
        world[WORLD_H - 1][x] = TILE_BEDROCK

    # Base/shaft structure starts below the surface row
    y = SURFACE_Y + 1
    start = WORLD_W // 3
    end = start + WORLD_W // 3
    mid = (start + end) // 2

    for x in range(mid - 6, mid + 7):
        world[y][x] = TILE_EMPTY
    world[y][mid - 6] = TILE_WALL
    world[y][mid + 6] = TILE_WALL
    for x in range(mid - 5, mid + 6):
        world[y][x] = TILE_ROOF

    for yy in range(SURFACE_Y + 1, min(WORLD_H - 1, SURFACE_Y + 6)):
        world[yy][mid] = TILE_EMPTY

    enforce_dirt_rules(world, min_cluster=3, passes=2)

    def clamp_band(lo: int, hi: int) -> Tuple[int, int]:
        lo2 = clamp(lo + SURFACE_Y, SURFACE_Y + 1, WORLD_H - 2)
        hi2 = clamp(hi + SURFACE_Y, SURFACE_Y + 1, WORLD_H - 2)
        if hi2 < lo2:
            lo2, hi2 = hi2, lo2
        return lo2, hi2

    coal_lo, coal_hi = clamp_band(*SPAWN_RANGES[TILE_COAL])
    phos_lo, phos_hi = clamp_band(*SPAWN_RANGES[TILE_PHOS])
    cop_lo,  cop_hi  = clamp_band(*SPAWN_RANGES[TILE_COPPER])
    iron_lo, iron_hi = clamp_band(*SPAWN_RANGES[TILE_IRON])
    gold_lo, gold_hi = clamp_band(*SPAWN_RANGES[TILE_GOLD])
    ura_lo,  ura_hi  = clamp_band(*SPAWN_RANGES[TILE_URANIUM])
    dia_lo,  dia_hi  = clamp_band(*SPAWN_RANGES[TILE_DIAMOND])

    place_ore_veins(rng, world, TILE_COAL,    coal_lo, coal_hi, 10.0, 20, 40, style="mix", mix_blob_prob=0.70)
    place_ore_veins(rng, world, TILE_PHOS,    phos_lo, phos_hi, 12.0, 15, 55, style="worm")
    place_ore_veins(rng, world, TILE_COPPER,  cop_lo,  cop_hi,   8.0,  7, 30, style="mix", mix_blob_prob=0.60)
    place_ore_veins(rng, world, TILE_IRON,    iron_lo, iron_hi,  7.5,  7, 30, style="blob")
    place_ore_veins(rng, world, TILE_GOLD,    gold_lo, gold_hi,  4.0,  6, 16, style="worm")
    place_ore_veins(rng, world, TILE_URANIUM, ura_lo,  ura_hi,   1.0,  1,  3, style="blob")
    place_ore_veins(rng, world, TILE_DIAMOND, dia_lo,  dia_hi,   0.8,  1,  6, style="blob")

    return world

# ============================================================
# Rendering helpers
# ============================================================

def draw_text_centered(surf, font, text, color, rect):
    img = font.render(text, True, color)
    r = img.get_rect(center=rect.center)
    surf.blit(img, r)

def tile_to_display(token: str) -> str:
    if token == TILE_EMPTY:
        return " "
    return token

def is_solid(tile: str) -> bool:
    return tile not in WALKABLE_TOKENS

def is_mineable(tile: str) -> bool:
    return tile in HARDNESS

def draw_outlined_text_centered(surf, font, text, fill_color, outline_color, rect, outline_px: int = 1):
    base = font.render(text, True, fill_color)
    br = base.get_rect(center=rect.center)
    for ox in (-outline_px, 0, outline_px):
        for oy in (-outline_px, 0, outline_px):
            if ox == 0 and oy == 0:
                continue
            oimg = font.render(text, True, outline_color)
            surf.blit(oimg, br.move(ox, oy))
    surf.blit(base, br)

def lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))

def fuel_bar_color(frac: float) -> Tuple[int, int, int]:
    frac = max(0.0, min(1.0, frac))
    r0, g0, b0 = (220, 70, 70)
    r1, g1, b1 = (70, 220, 110)
    return (lerp(r0, r1, frac), lerp(g0, g1, frac), lerp(b0, b1, frac))

def draw_bar(surf, rect: pygame.Rect, frac: float, back=(30, 30, 36), border=(80, 85, 100)):
    frac = max(0.0, min(1.0, frac))
    pygame.draw.rect(surf, back, rect)
    inner = pygame.Rect(rect.x, rect.y, int(rect.w * frac), rect.h)
    pygame.draw.rect(surf, fuel_bar_color(frac), inner)
    pygame.draw.rect(surf, border, rect, 2)

def is_star_at(x: int, y: int) -> bool:
    n = (x * 928371 + y * 123457) & 0xFFFFFFFF
    n ^= (n >> 13)
    n *= 1274126177
    n &= 0xFFFFFFFF

    # 0 at surface, 1 at top of sky
    if SURFACE_Y <= 0:
        sky_frac = 1.0
    else:
        sky_frac = (SURFACE_Y - y) / SURFACE_Y

    sky_frac = max(0.0, min(1.0, sky_frac))

    sky_frac= sky_frac ** 2.0

    # density gradient
    min_chance = 2   # near surface = 1%
    max_chance = 45  # top of sky = 10%

    chance = int(min_chance + (max_chance - min_chance) * sky_frac)

    return (n % 100) < chance

def get_star_brightness(x: int, y: int, time_seconds: float) -> int:
    seed = (x * 928371 + y * 123457) & 0xFFFFFFFF
    phase = (seed % 1000) / 1000.0

    wave1 = math.sin(time_seconds * 2.8 + phase * 6.28318)
    wave2 = math.sin(time_seconds * 7.5 + phase * 12.56636) * 0.35
    wave = wave1 + wave2

    base = 115 + (seed % 45)
    amp = 42 + (seed % 28)

    brightness = int(base + wave * amp)
    return max(50, min(255, brightness))

# ============================================================
# Save / Load (3 slots)
# ============================================================

SAVE_DIR = "mine_ascii_saves"
os.makedirs(SAVE_DIR, exist_ok=True)

def slot_path(slot: int) -> str:
    return os.path.join(SAVE_DIR, f"slot{slot}.json")

def slot_exists(slot: int) -> bool:
    return os.path.exists(slot_path(slot))

def delete_save(slot: int) -> bool:
    p = slot_path(slot)
    if os.path.exists(p):
        os.remove(p)
        return True
    return False

def save_game(slot: int, state: dict) -> None:
    with open(slot_path(slot), "w", encoding="utf-8") as f:
        json.dump(state, f)

def load_game(slot: int) -> Optional[dict]:
    p = slot_path(slot)
    if not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


# ============================================================
# Main
# ============================================================

def main():
    try:
        pygame.mixer.pre_init(44100, -16, 2, 512)
    except pygame.error:
        pass

    pygame.init()

    try:
        pygame.mixer.init()
    except pygame.error:
        pass
    pygame.display.set_caption("Mine Ascii")

    music_channel = pygame.mixer.Channel(0)
    shop_channel = pygame.mixer.Channel(1)

    game_music = pygame.mixer.Sound(GAME_MUSIC_PATH)
    shop_music = pygame.mixer.Sound(SHOP_MUSIC_PATH)

    game_music.set_volume(MUSIC_VOLUME)
    shop_music.set_volume(MUSIC_VOLUME)

    menu_move_sfx = make_sine_beep(freq=880, duration_ms=50, volume=0.35)
    menu_confirm_sfx = make_sine_beep(freq=1200, duration_ms=70, volume=0.4)

    font = pygame.font.SysFont("consolas", 16)
    hud_font = pygame.font.SysFont("consolas", 16)
    menu_font = pygame.font.SysFont("consolas", 18, bold=True)
    menu_font_small = pygame.font.SysFont("consolas", 16)
    art_font = pygame.font.SysFont("consolas", 16)

    sample = font.render("WW", True, FG)
    cell_w = sample.get_width() + 2
    cell_h = sample.get_height() + 2

    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    screen_w, screen_h = screen.get_size()
    clock = pygame.time.Clock()

    current_music = None

    start_game_sfx = safe_load_sound(START_GAME_SFX_PATH)
    if start_game_sfx:
        start_game_sfx.set_volume(SFX_VOLUME)

    grid_px_w = max(200, screen_w - PANEL_W)
    grid_px_h = max(200, screen_h - HUD_H)
    view_w = max(10, grid_px_w // cell_w)
    view_h = max(10, grid_px_h // cell_h)

    grid_draw_w = view_w * cell_w
    grid_draw_h = view_h * cell_h
    grid_origin_x = 0
    grid_origin_y = 0

    # ----------------------------
    # Terminal main menu
    # ----------------------------
    title_lines = [
        r" __    __     __     __   __     ______     ______     ______     ______     __     __    ",
        r"/\ `-./  \   /\ \   /\ `-.\ \   /\  ___\   /\  __ \   /\  ___\   /\  ___\   /\ \   /\ \   ",
        r"\ \ \-./\ \  \ \ \  \ \ \-.  \  \ \  __\   \ \  __ \  \ \___  \  \ \ \____  \ \ \  \ \ \  ",
        r" \ \_\ \ \_\  \ \_\  \ \_\\`\_\  \ \_____\  \ \_\ \_\  \/\_____\  \ \_____\  \ \_\  \ \_\  ",
        r"  \/_/  \/_/   \/_/   \/_/ \/_/   \/_____/   \/_/\/_/   \/_____/   \/_____/   \/_/   \/_/  ",
        
        "Select a save slot:",
        r"",
        "  [1] SAVE SLOT 1   ({S1})",
        "  [2] SAVE SLOT 2   ({S2})",
        "  [3] SAVE SLOT 3   ({S3})",
        "  [4] DELETE MODE",
        r"",
        "Use ↑/↓ to choose, or press 1/2/3. ENTER to play. ESC to quit.",
    ]

    def build_menu_lines(selected_slot: int, delete_mode: bool) -> List[str]:
        s1 = "LOAD" if slot_exists(1) else "NEW "
        s2 = "LOAD" if slot_exists(2) else "NEW "
        s3 = "LOAD" if slot_exists(3) else "NEW "
        lines = [ln.format(S1=s1, S2=s2, S3=s3) for ln in title_lines]

        if delete_mode:
            lines[6] = "DELETE A SAVE SLOT:"
            lines[12] = "ENTER = delete selected save ESC = exit delete mode"
        for i, ln in enumerate(lines):
            t = ln.strip()
            if t.startswith("[1]") and selected_slot == 1:
                lines[i] = "> " + t
            elif t.startswith("[2]") and selected_slot == 2:
                lines[i] = "> " + t
            elif t.startswith("[3]") and selected_slot == 3:
                lines[i] = "> " + t
            elif t.startswith("[1]") or t.startswith("[2]") or t.startswith("[3]"):
                lines[i] = "  " + t
        return lines

    selected_slot = 1
    delete_mode=False
    menu_lines_full = build_menu_lines(selected_slot, delete_mode)

    line_i = 0
    char_i = 0
    revealed_lines: List[str] = [""] * len(menu_lines_full)
    type_speed_chars_per_sec = 85.0
    type_accum = 0.0
    menu_done = False

    cursor_blink_t = 0.0
    cursor_on = True
    CURSOR_PERIOD = 0.55

    def render_menu(dt: float):
        nonlocal line_i, char_i, type_accum, menu_done, cursor_blink_t, cursor_on, menu_lines_full

        menu_lines_full = build_menu_lines(selected_slot, delete_mode)

        if not menu_done:
            type_accum += dt * type_speed_chars_per_sec
            while type_accum >= 1.0 and not menu_done:
                type_accum -= 1.0
                if line_i >= len(menu_lines_full):
                    menu_done = True
                    break

                target = menu_lines_full[line_i]
                if char_i < len(target):
                    revealed_lines[line_i] = target[:char_i + 1]
                    char_i += 1
                else:
                    line_i += 1
                    char_i = 0

                if line_i >= len(menu_lines_full):
                    menu_done = True

        cursor_blink_t += dt
        if cursor_blink_t >= CURSOR_PERIOD:
            cursor_blink_t = 0.0
            cursor_on = not cursor_on

        screen.fill((0, 0, 0))
        x, y = 20, 20

        for idx, full in enumerate(menu_lines_full):
            shown = full if menu_done else revealed_lines[idx]
            if shown.startswith(">"):
                color = TERM_FG
                fnt = menu_font
            else:
                color = TERM_DIM
                fnt = menu_font_small

            img = fnt.render(shown, True, color)
            screen.blit(img, (x, y))
            y += img.get_height() + 2

        if menu_done:
            prompt = ">> "
            prompt_img = menu_font_small.render(prompt, True, TERM_DIM)
            screen.blit(prompt_img, (x, y + 10))
            if cursor_on:
                cursor_img = menu_font_small.render("█", True, TERM_FG)
                screen.blit(cursor_img, (x + prompt_img.get_width(), y + 10))

        pygame.display.flip()

    pygame.event.clear()
    
    pygame.mixer.music.load(TITLE_MUSIC_PATH)
    pygame.mixer.music.play(-1)
    menu_running = True
    while menu_running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()

                if not menu_done and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    menu_confirm_sfx.play()
                    for i, ln in enumerate(menu_lines_full):
                        revealed_lines[i] = ln
                    menu_done = True
                    continue

                if menu_done:
                    if event.key == pygame.K_UP:
                        selected_slot = 3 if selected_slot == 1 else selected_slot - 1
                        menu_move_sfx.play()
                    elif event.key == pygame.K_DOWN:
                        selected_slot = 1 if selected_slot == 3 else selected_slot + 1
                        menu_move_sfx.play()
                    elif event.key == pygame.K_1:
                        selected_slot = 1
                        menu_move_sfx.play()
                    elif event.key == pygame.K_2:
                        selected_slot = 2
                        menu_move_sfx.play()
                    elif event.key == pygame.K_3:
                        selected_slot = 3
                        menu_move_sfx.play()
                    elif event.key == pygame.K_4:
                        delete_mode = not delete_mode
                        menu_move_sfx.play()
                    elif event.key == pygame.K_ESCAPE:
                        if delete_mode:
                            delete_mode = False
                        else:
                            pygame.quit()
                            sys.exit()
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        if delete_mode:
                            if delete_save(selected_slot):
                                delete_mode = False
                                menu_lines_full = build_menu_lines(selected_slot, delete_mode)
                                for i, ln in enumerate(menu_lines_full):
                                    revealed_lines[i] = ln
                            else:
                                delete_mode = False
                        else:
                            if start_game_sfx:
                                start_game_sfx.play()
                            menu_running = False
        render_menu(dt)
    pygame.mixer.music.stop()

    # ----------------------------
    # Load or New
    # ----------------------------
    loaded = load_game(selected_slot)
    INVENTORY_ITEMS = list(HARDNESS.keys()) + [FERTILIZER, ITEM_GRAIN, ITEM_ANIMAL_BYPRODUCT]
    if loaded is None:
        world = generate_world(seed=None, dirt_extend=7)
        explored = [[False for _ in range(WORLD_W)] for _ in range(WORLD_H)]
        start_x = WORLD_W // 2
        player = Player(x=start_x, y=SURFACE_Y, aim_dir="RIGHT", side_dir="RIGHT")
        inventory: Dict[str, int] = {k: 0 for k in INVENTORY_ITEMS}
        inventory[TILE_COAL] = 5
        reserve: Dict[str, int] = {}
        drill_level = 1
        drill_speed_mult = 1.0
        fuel_level = 500
        fuel_tank_level = 1
        fuel_capacity = 500
        engine_level = 1
        engine_speed_mult = 1.0
        storage_level = 1
        max_inventory = 25
        reserve_level = 1
        reserve_capacity = RESERVE_CAPACITY_BY_LEVEL[reserve_level]
        farms = []
        tokens = 0

    else:
        world = loaded.get("world")
        if not world:
            world = generate_world(seed=None, dirt_extend=7)
            explored = [[False for _ in range(WORLD_W)] for _ in range(WORLD_H)]
        else:
            explored = loaded.get("explored")
            if not explored:
                explored = [[False for _ in range(WORLD_W)] for _ in range(WORLD_H)]

    # Player

        p = loaded["player"]
        player = Player(
            x=int(p.get("x", WORLD_W // 2)),
            y=int(p.get("y", SURFACE_Y)),
            aim_dir=p.get("aim_dir", "RIGHT"),
            side_dir=p.get("side_dir", "RIGHT")
        )
        
        

        inventory = loaded.get("inventory") or {k: 0 for k in INVENTORY_ITEMS}
        for k in INVENTORY_ITEMS:
            inventory.setdefault(k, 0)

        tokens = int(loaded.get("tokens", 0))

        reserve = loaded.get("reserve", {}) or {}

        drill_level = loaded.get("drill_level", 1)
        drill_speed_mult = loaded.get("drill_speed_mult", 1.0)

        fuel_level = loaded.get("fuel_level", 500)
        fuel_tank_level = loaded.get("fuel_tank_level", 1)
        fuel_capacity = loaded.get("fuel_capacity", 500)

        engine_level = loaded.get("engine_level", 1)
        engine_speed_mult = loaded.get("engine_speed_mult", 1.0)

        storage_level = loaded.get("storage_level", 1)
        max_inventory = loaded.get("max_inventory", 25)

        reserve_level = int(loaded.get("reserve_level", 1))
        reserve_level = max(1, min(RESERVE_MAX_LEVEL, reserve_level))
        reserve_capacity = RESERVE_CAPACITY_BY_LEVEL[reserve_level]

        farms = loaded.get("farms", [])
        if farms is None:
            farms =[]


        # ---- sanity clamps ----
        player.x = clamp(player.x, 0, WORLD_W - 1)
        player.y = clamp(player.y, SURFACE_Y, WORLD_H - 1)
        fuel_capacity = max(100, fuel_capacity)
        fuel_level = max(0, min(fuel_level, fuel_capacity))
        max_inventory = max(25, max_inventory)

      
    def get_tile(x: int, y: int) -> str:
        if 0 <= y < WORLD_H and 0 <= x < WORLD_W:
            return world[y][x]
        return TILE_BEDROCK

    def set_tile(x: int, y: int, tile: str):
        if 0 <= y < WORLD_H and 0 <= x < WORLD_W:
            world[y][x] = tile

    toast_text = ""
    toast_timer = 0.0

    comm_messages = []
    MAX_COMM_MESSAGES = 8

    def toast(msg: str, seconds: float = 1.2):
        nonlocal toast_text, toast_timer, comm_messages

        toast_text = msg
        toast_timer = seconds

        comm_messages.append(msg)
        if len(comm_messages) > MAX_COMM_MESSAGES:
            comm_messages = comm_messages[-MAX_COMM_MESSAGES:]

    def total_inventory_count(inv: dict) -> int:
        return sum(inv.get(k, 0) for k in INVENTORY_ITEMS)

    def total_reserve_count(res: dict) -> int:
        return sum(res.get(k, 0) for k in INVENTORY_ITEMS)

    def reserve_space_left() -> int:
        return max(0, reserve_capacity - total_reserve_count(reserve))

    def reveal_area(cx: int, cy: int, radius: int = 3):
        for yy in range(cy - radius, cy + radius + 1):
            for xx in range(cx - radius, cx + radius + 1):
                if in_bounds(xx, yy):
                    explored[yy][xx] = True
    
    def reveal_initial_ground_layers(layers: int = 8):
        start_y = SURFACE_Y
        end_y = min(WORLD_H, SURFACE_Y + layers + 1)

        for y in range(start_y, end_y):
            for x in range(WORLD_W):
                explored[y][x] = True

    reveal_initial_ground_layers(layers=10)
    reveal_area(player.x, player.y, radius=4)

    workshop_open = False
    was_on_workshop = False

    shop_open = False
    was_on_shop = False
    shop_msg = ""
    shop_msg_timer = 0.0

    pause_open = False
    pause_selected = 0
    pause_items = ["Resume", "Save", "Main Menu", "Quit"]

    panel_focus = False
    panel_selected = 0

    workshop_msg = ""
    workshop_msg_timer = 0.0

    workshop_tab = "UPGRADES"
    grain_farm_timer = 0.0
    animal_farm_byp_timer = 0.0
    animal_farm_grain_timer = 0.0


    ## COMMS - Use add_comm_message("Message") later for story updates
    def add_comm_message(msg: str):
        nonlocal comm_messages

        comm_messages.append(msg)
        if len(comm_messages) > MAX_COMM_MESSAGES:
            comm_messages = comm_messages[-MAX_COMM_MESSAGES:]


    def workshop_toast(msg: str, seconds: float = 1.4):
        nonlocal workshop_msg, workshop_msg_timer
        workshop_msg = msg
        workshop_msg_timer = seconds

    def shop_toast(msg: str, seconds: float = 1.4):
        nonlocal shop_msg, shop_msg_timer
        shop_msg = msg
        shop_msg_timer = seconds

    def current_step_cooldown() -> float:
        return BASE_STEP_COOLDOWN / engine_speed_mult

    def build_state() -> dict:
        return {
            "world": world,
            "explored": explored,
            "player": {"x": player.x, "y": player.y, "aim_dir": player.aim_dir, "side_dir": player.side_dir},
            "inventory": inventory,
            "reserve": reserve,
            "tokens": tokens,
            "drill_level": drill_level,
            "drill_speed_mult": drill_speed_mult,
            "fuel_level": fuel_level,
            "fuel_tank_level": fuel_tank_level,
            "fuel_capacity": fuel_capacity,
            "engine_level": engine_level,
            "engine_speed_mult": engine_speed_mult,
            "storage_level": storage_level,
            "max_inventory": max_inventory,
            "reserve_level": reserve_level,
            "farms": farms,
        }

    def panel_rows() -> List[Tuple[str, str]]:
        rows: List[Tuple[str, str]] = []
        rows.append(("Fuel", f"{fuel_level}/{fuel_capacity}"))
        rows.append(("Depth", f"{max(0, player.y - SURFACE_Y)}/{WORLD_H_LAYERS}"))
        rows.append(("Drill Level", str(drill_level)))
        rows.append(("Fuel Tank Level", str(fuel_tank_level)))
        rows.append(("Engine Level", str(engine_level)))
        rows.append(("Storage", f"{total_inventory_count(inventory)}/{max_inventory}"))
        rows.append(("Tokens", str(tokens)))
        rows.append(("", ""))
        rows.append(("Carried", ""))
        for k in [TILE_DIRT, TILE_STONE, TILE_COAL, TILE_PHOS, TILE_COPPER, TILE_IRON, TILE_GOLD, TILE_URANIUM, TILE_DIAMOND, FERTILIZER, ITEM_GRAIN, ITEM_ANIMAL_BYPRODUCT]:
            if inventory.get(k, 0) > 0:
                rows.append((f"  {RESOURCE_NAME.get(k, k)}", str(inventory.get(k, 0))))
        rows.append(("", ""))
        rows.append(("Reserve (press X on |``|)", ""))
        for k in [TILE_DIRT,TILE_COAL, TILE_COPPER, TILE_IRON, TILE_GOLD, TILE_DIAMOND, TILE_URANIUM, TILE_PHOS, FERTILIZER, ITEM_GRAIN, ITEM_ANIMAL_BYPRODUCT]:
            if k in reserve:
                rows.append((f"  {RESOURCE_NAME.get(k, k)}", str(reserve.get(k, 0))))
        rows.append(("Reserve Level", str(reserve_level)))
        rows.append(("Reserve Storage", f"{total_reserve_count(reserve)}/{reserve_capacity}"))
        rows.append(("", ""))
        return rows

    # Fuel helpers
    FUEL_PER_COAL = 100

    def refuel_one_from_sources() -> bool:
        nonlocal fuel_level
        if fuel_level >= fuel_capacity:
            return False
        if inventory.get(TILE_COAL, 0) > 0:
            inventory[TILE_COAL] -= 1
            fuel_level = min(fuel_capacity, fuel_level + FUEL_PER_COAL)
            return True
        if get_tile(player.x, player.y) == TILE_RESERVE and reserve.get(TILE_COAL, 0) > 0:
            reserve[TILE_COAL] -= 1
            fuel_level = min(fuel_capacity, fuel_level + FUEL_PER_COAL)
            return True
        return False

    def autofill_fuel_on_door():
        nonlocal fuel_level
        if get_tile(player.x, player.y) != TILE_DOOR:
            return
        if fuel_level >= fuel_capacity:
            return

        start = fuel_level
        while fuel_level < fuel_capacity and inventory.get(TILE_COAL, 0) > 0:
            inventory[TILE_COAL] -= 1
            fuel_level = min(fuel_capacity, fuel_level + FUEL_PER_COAL)
        while fuel_level < fuel_capacity and reserve.get(TILE_COAL, 0) > 0:
            reserve[TILE_COAL] -= 1
            fuel_level = min(fuel_capacity, fuel_level + FUEL_PER_COAL)

        if fuel_level > start:
            toast("Auto-refueled at base door.", 1.0)

    def deposit_to_reserve():
        moved_any = False

        for k in list(INVENTORY_ITEMS):
            amt = inventory.get(k, 0)
            if amt <= 0:
                continue

            space = reserve_space_left()
            if space <= 0:
                break

            move_amt = min(amt, space)
            reserve[k] = reserve.get(k, 0) + move_amt
            inventory[k] -= move_amt
            moved_any = True

        if moved_any:
            toast("Deposited to reserve.", 1.0)
        else:
            if reserve_space_left() <= 0:
                toast("Reserve full.", 1.0)
            else:
                toast("Nothing to deposit.", 1.0)

    # Spend helper (carried + reserve)
    def combined_inventory() -> Dict[str, int]:
        comb = dict(inventory)
        for k, v in reserve.items():
            comb[k] = comb.get(k, 0) + v
        return comb

    def spend_from_sources(cost: dict) -> bool:
        comb = combined_inventory()
        if not can_afford(cost, comb):
            return False
        for mat, amt in cost.items():
            take = min(amt, inventory.get(mat, 0))
            if take:
                inventory[mat] -= take
                amt -= take
            if amt:
                reserve[mat] = reserve.get(mat, 0) - amt
        for mat in list(inventory.keys()):
            if inventory[mat] < 0:
                inventory[mat] = 0
        for mat in list(reserve.keys()):
            if reserve[mat] < 0:
                reserve[mat] = 0
        return True

    def get_reserve_x() -> int:
        for x in range(WORLD_W):
            if get_tile(x, SURFACE_Y) == TILE_RESERVE:
                return x
        return WORLD_W // 2
    
    def handle_reserve_upgrade():
        nonlocal reserve_level, reserve_capacity

        if reserve_level >= RESERVE_MAX_LEVEL:
            workshop_toast("Reserve already max level.", 1.4)
            return

        cost = RESERVE_UPGRADE_COSTS.get(reserve_level, {})

        if spend_from_sources(cost):
            reserve_level += 1
            reserve_capacity = RESERVE_CAPACITY_BY_LEVEL[reserve_level]
            workshop_toast(f"Reserve upgraded to Level {reserve_level}.")
        else:
            workshop_toast("Insufficient resources", 1.6)

    def next_farm_position() -> Tuple[int, int]:
        reserve_x = get_reserve_x()
        farm_index = len(farms)
        x = reserve_x - 2 - (farm_index * 2)
        y = SURFACE_Y
        return x, y

    def can_place_farm_at(x: int, y: int) -> bool:
        if not in_bounds(x, y):
            return False
        tile = get_tile(x, y)
        return tile in (TILE_EMPTY, TILE_PLATFORM)

    def place_farm(farm_type: str) -> bool:
        x, y = next_farm_position()
        if not can_place_farm_at(x, y):
            return False

        if farm_type == "grain":
            set_tile(x, y, TILE_GRAIN_FARM)
            farms.append({"type": "grain", "x": x, "y": y})
            return True

        if farm_type == "animal":
            set_tile(x, y, TILE_ANIMAL_FARM)
            farms.append({"type": "animal", "x": x, "y": y})
            return True

        return False

    def run_farm_tick(produce_grain: bool, produce_byp: bool, consume_grain: bool):
        produced_grain = 0
        produced_byp = 0
        consumed_grain = 0

        for farm in farms:
            farm_type = farm.get("type", "")

            if farm_type == "grain":
                if produce_grain:
                    space = reserve_space_left()
                    add_amt = min(10, space)

                    if add_amt > 0:
                        reserve[ITEM_GRAIN] = reserve.get(ITEM_GRAIN, 0) + add_amt
                        produced_grain += add_amt

            elif farm_type == "animal":
                if consume_grain and reserve.get(ITEM_GRAIN, 0) > 0:
                    reserve[ITEM_GRAIN] -= 1
                    consumed_grain += 1

                if produce_byp:
                    space = reserve_space_left()
                    add_amt = min(10, space)

                    if add_amt > 0:
                        reserve[ITEM_ANIMAL_BYPRODUCT] = reserve.get(ITEM_ANIMAL_BYPRODUCT, 0) + add_amt
                        produced_byp += add_amt

        if produced_grain > 0 or produced_byp > 0 or consumed_grain > 0:
            parts = []
            if produced_grain > 0:
                parts.append(f"+{produced_grain} Grain")
            if consumed_grain > 0:
                parts.append(f"-{consumed_grain} Grain")
            if produced_byp > 0:
                parts.append(f"+{produced_byp} Animal Byproduct")
            toast("Farm Tick: " + ", ".join(parts), 0.8)

        return produced_grain > 0 or produced_byp > 0 or consumed_grain > 0
        produced_grain = 0
        produced_byp = 0
        consumed_grain = 0

        for farm in farms:
            farm_type = farm.get("type", "")

            if farm_type == "grain":
                if produce_grain:
                    reserve[ITEM_GRAIN] = reserve.get(ITEM_GRAIN, 0) + 10
                    produced_grain += 10

            elif farm_type == "animal":
                if consume_grain and reserve.get(ITEM_GRAIN, 0) > 0:
                    reserve[ITEM_GRAIN] -= 1
                    consumed_grain += 1

                if produce_byp:
                    reserve[ITEM_ANIMAL_BYPRODUCT] = reserve.get(ITEM_ANIMAL_BYPRODUCT, 0) + 10
                    produced_byp += 10

        if produced_grain > 0 or produced_byp > 0 or consumed_grain > 0:
            parts = []
            if produced_grain > 0:
                parts.append(f"+{produced_grain} Grain")
            if consumed_grain > 0:
                parts.append(f"-{consumed_grain} Grain")
            if produced_byp > 0:
                parts.append(f"+{produced_byp} Animal Byproduct")
            toast("Farm Tick: " + ", ".join(parts), 0.8)

        return (produced_grain > 0 or produced_byp > 0 or consumed_grain > 0)

    def structure_line(num: int, name: str, cost: dict) -> str:
        return f"[{num}] {name}: Cost: {fmt_cost(cost)}"

    def count_farms(farm_type: str) -> int:
        return sum(1 for farm in farms if farm.get('type') == farm_type)



    #Sell Helper

    def sell_item_for_tokens(item_key: str, value_each: int, sell_all: bool):
        nonlocal tokens

        total_available = inventory.get(item_key, 0) + reserve.get(item_key, 0)
        if total_available <= 0:
            shop_toast("Nothing to sell.", 1.4)
            return

        amount_to_sell = total_available if sell_all else 1
        amount_remaining = amount_to_sell

        from_inventory = min(inventory.get(item_key, 0), amount_remaining)
        inventory[item_key] = inventory.get(item_key, 0) - from_inventory
        amount_remaining -= from_inventory

        if amount_remaining > 0:
            from_reserve = min(reserve.get(item_key, 0), amount_remaining)
            reserve[item_key] = reserve.get(item_key, 0) - from_reserve
            amount_remaining -= from_reserve

        sold = amount_to_sell - amount_remaining
        tokens += sold * value_each

        item_name = RESOURCE_NAME.get(item_key, item_key)
        shop_toast(f"Sold {sold} {item_name} for {sold * value_each} Tokens.", 1.4)


    # Movement + mining
    mining: Optional[MiningState] = None
    step_timer = 0.0

    def do_step(move_dir: str, step_cost: int = 1):
        nonlocal mining, fuel_level

        if fuel_level <= 0:
            toast("Out of fuel.", 1.0)
            return

        dx, dy = DIRS[move_dir]
        tx, ty = player.x + dx, player.y + dy

        # Prevent travel into sky rows above the surface
        if ty < SURFACE_Y:
            mining = None
            return
        
        target_tile = get_tile(tx, ty)

        drilling_allowed = (move_dir == player.aim_dir)

        if not is_solid(target_tile):
            player.x, player.y = tx, ty
            mining = None
            fuel_level = max(0, fuel_level - step_cost)
            reveal_area(player.x, player.y, radius=3)
            return

        if drilling_allowed and is_mineable(target_tile):
            if mining and mining.target == (tx, ty) and mining.tile == target_tile:
                mining.progress += current_step_cooldown() * drill_speed_mult
            else:
                mining = MiningState(
                    target=(tx, ty),
                    tile=target_tile,
                    progress=0.0,
                    required=HARDNESS[target_tile],
                )

            fuel_level = max(0, fuel_level - step_cost)

            if mining.progress >= mining.required:
                if total_inventory_count(inventory) >= max_inventory:
                    toast("Inventory full.", 1.1)
                    mining = None
                    return
                inventory[mining.tile] = inventory.get(mining.tile, 0) + 1
                set_tile(tx, ty, TILE_EMPTY)
                player.x, player.y = tx, ty
                mining = None
                reveal_area(player.x, player.y, radius=3)
        else:
            mining = None
            fuel_level = max(0, fuel_level - step_cost)

    def rect_contains(room: dict, x: int, y: int) -> bool:
        x0, y0, w, h = room["x0"], room["y0"], room["w"], room["h"]
        return (x0 <= x < x0 + w) and (y0 <= y < y0 + h)

    # ============================================================
    # Main loop
    # ============================================================
    return_to_title = False

    music_channel.play(game_music, loops=-1)

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        step_timer += dt

        if toast_timer > 0:
            toast_timer -= dt
            if toast_timer <= 0:
                toast_text = ""
                toast_timer = 0.0

        if workshop_msg_timer > 0:
            workshop_msg_timer -= dt
            if workshop_msg_timer <= 0:
                workshop_msg = ""
                workshop_msg_timer = 0.0
        
        if shop_msg_timer > 0:
            shop_msg_timer -= dt
            if shop_msg_timer <= 0:
                shop_msg = ""
                shop_msg_timer = 0.0
        
        grain_farm_timer += dt
        animal_farm_byp_timer += dt
        animal_farm_grain_timer += dt

        do_grain_production = False
        do_animal_byp = False
        do_animal_grain_consume = False

        while grain_farm_timer >= GRAIN_FARM_TICK_SECONDS:
            grain_farm_timer -= GRAIN_FARM_TICK_SECONDS
            do_grain_production = True

        while animal_farm_byp_timer >= ANIMAL_FARM_BYP_TICK_SECONDS:
            animal_farm_byp_timer -= ANIMAL_FARM_BYP_TICK_SECONDS
            do_animal_byp = True

        while animal_farm_grain_timer >= ANIMAL_FARM_GRAIN_CONSUME_SECONDS:
            animal_farm_grain_timer -= ANIMAL_FARM_GRAIN_CONSUME_SECONDS
            do_animal_grain_consume = True

        if do_grain_production or do_animal_byp or do_animal_grain_consume:
            run_farm_tick(
                produce_grain=do_grain_production,
                produce_byp=do_animal_byp,
                consume_grain=do_animal_grain_consume
            )


        keys_now = pygame.key.get_pressed()
        shift_held = bool(keys_now[pygame.K_LSHIFT] or keys_now[pygame.K_RSHIFT])

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:

                # R refuel
                if event.key == pygame.K_r and not pause_open and not workshop_open and not shop_open:
                    if refuel_one_from_sources():
                        toast(f"Refueled +{FUEL_PER_COAL}.")
                    else:
                        if fuel_level >= fuel_capacity:
                            toast("Fuel tank already full.", 1.0)
                        else:
                            if reserve.get(TILE_COAL, 0) > 0 and get_tile(player.x, player.y) != TILE_RESERVE:
                                toast("Go to |``| to use reserve coal.", 1.3)
                            else:
                                toast("No coal to refuel.", 1.2)

                # PRESS X to deposit (only if standing on reserve tile)
                if event.key == pygame.K_x and not pause_open and not workshop_open and not shop_open:
                    if get_tile(player.x, player.y) == TILE_RESERVE:
                        deposit_to_reserve()
                    else:
                        toast("Go to |``| to deposit.", 1.0)

                # TAB panel focus
                if event.key == pygame.K_TAB and not workshop_open and not pause_open and not shop_open:
                    panel_focus = not panel_focus
                    mining = None

                # Pause
                if event.key == pygame.K_ESCAPE and not workshop_open and not shop_open:
                    pause_open = not pause_open
                    panel_focus = False
                    mining = None

                # Panel nav
                if panel_focus and not pause_open and not workshop_open and not shop_open:
                    rows = panel_rows()

                    def step_sel(delta: int):
                        nonlocal panel_selected
                        if not rows:
                            return
                        tries = 0
                        panel_selected = (panel_selected + delta) % len(rows)
                        while tries < len(rows) and rows[panel_selected][0] == "" and rows[panel_selected][1] == "":
                            panel_selected = (panel_selected + delta) % len(rows)
                            tries += 1

                    if event.key == pygame.K_UP:
                        step_sel(-1)
                    elif event.key == pygame.K_DOWN:
                        step_sel(1)

                # Pause menu
                if pause_open:
                    if event.key == pygame.K_UP:
                        pause_selected = (pause_selected - 1) % len(pause_items)
                    elif event.key == pygame.K_DOWN:
                        pause_selected = (pause_selected + 1) % len(pause_items)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        choice = pause_items[pause_selected]
                        if choice == "Resume":
                            pause_open = False
                        elif choice == "Save":
                            save_game(selected_slot, build_state())
                            toast("Game Saved.")
                        elif choice == "Load":
                            maybe = load_game(selected_slot)
                            if maybe is None:
                                toast("No save in this slot.", 1.4)
                            else:
                                world = maybe["world"]
                                explored = maybe.get("explored") or [[False for _ in range(WORLD_W)] for _ in range(WORLD_H)]
                                p = maybe["player"]
                                player.x, player.y = p["x"], p["y"]
                                player.aim_dir = p.get("aim_dir", "RIGHT")
                                player.side_dir = p.get("side_dir", "RIGHT")
                                inventory = maybe.get("inventory") or {k: 0 for k in INVENTORY_ITEMS}
                                for k in INVENTORY_ITEMS:
                                    inventory.setdefault(k, 0)
                                reserve = maybe.get("reserve", {}) or {}
                                drill_level = maybe.get("drill_level", 1)
                                drill_speed_mult = maybe.get("drill_speed_mult", 1.0)
                                fuel_level = maybe.get("fuel_level", 500)
                                fuel_tank_level = maybe.get("fuel_tank_level", 1)
                                fuel_capacity = maybe.get("fuel_capacity", 500)
                                engine_level = maybe.get("engine_level", 1)
                                engine_speed_mult = maybe.get("engine_speed_mult", 1.0)
                                storage_level = maybe.get("storage_level", 1)
                                max_inventory = maybe.get("max_inventory", 25)
                                mining = None
                                toast("Loaded.")
                        elif choice == "Main Menu":
                            return_to_title = True
                        elif choice == "Quit":
                            running = False

                # workshop close
                if workshop_open and event.key == pygame.K_e:
                    workshop_open = False
                    workshop_msg = ""
                    workshop_msg_timer = 0.0
                    shop_channel.stop()
                    music_channel.unpause()

                # workshop upgrades (1-5)
                if workshop_open and event.key == pygame.K_LEFT:
                    workshop_tab = "UPGRADES"
                    workshop_msg = ""
                    continue
                if workshop_open and event.key == pygame.K_RIGHT:
                    workshop_tab = "STRUCTURES"
                    workshop_msg = ""
                    continue

                if workshop_open and event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                    
                    if workshop_tab == "UPGRADES":
                    
                        if event.key == pygame.K_1:
                            if spend_from_sources(FERTILIZER_COST):
                                inventory[FERTILIZER] = inventory.get(FERTILIZER, 0) + 1
                                workshop_toast("Purchased Fertilizer.")
                            else:
                                workshop_toast("Insufficient resources", 1.6)

                        elif event.key == pygame.K_2 and drill_level < MAX_LEVEL:
                            cost = DRILL_UPGRADE_COSTS.get(drill_level, {})
                            if spend_from_sources(cost):
                                drill_speed_mult *= apply_upgrade_multiplier(drill_level)
                                drill_level += 1
                                workshop_toast("Upgraded Drill.")
                            else:
                                workshop_toast("Insufficient resources", 1.6)

                        elif event.key == pygame.K_3 and fuel_tank_level < MAX_LEVEL:
                            cost = FUEL_UPGRADE_COSTS.get(fuel_tank_level, {})
                            if spend_from_sources(cost):
                                fuel_capacity += 100
                                fuel_tank_level += 1
                                workshop_toast("Upgraded Fuel Tank.")
                            else:
                                workshop_toast("Insufficient resources", 1.6)

                        elif event.key == pygame.K_4 and engine_level < MAX_LEVEL:
                            cost = ENGINE_UPGRADE_COSTS.get(engine_level, {})
                            if spend_from_sources(cost):
                                engine_speed_mult *= apply_upgrade_multiplier(engine_level)
                                engine_level += 1
                                workshop_toast("Upgraded Engine.")
                            else:
                                workshop_toast("Insufficient resources", 1.6)

                        elif event.key == pygame.K_5 and storage_level < MAX_LEVEL:
                            cost = STORAGE_UPGRADE_COSTS.get(storage_level, {})
                            if spend_from_sources(cost):
                                max_inventory += 25
                                storage_level += 1
                                workshop_toast("Upgraded Storage.")
                            else:
                                workshop_toast("Insufficient resources", 1.6)
                    elif workshop_tab == "STRUCTURES":
                        if event.key == pygame.K_1:
                            if spend_from_sources(GRAIN_FARM_COST):
                                if place_farm("grain"):
                                    workshop_toast("Grain Farm placed.")
                                else:
                                    workshop_toast("Insufficient Resources", 1.6)
                        elif event.key == pygame.K_2:
                            if spend_from_sources(ANIMAL_FARM_COST):
                                if place_farm("animal"):
                                    workshop_toast("Animal Farm placed.")
                                else:
                                    workshop_toast("Insufficient Resources", 1.6)
                        elif event.key == pygame.K_3:
                            handle_reserve_upgrade()
                if shop_open and event.key == pygame.K_e:
                    shop_open = False
                    shop_msg = ""
                    shop_msg_timer = 0.0
                    shop_channel.stop()
                    music_channel.unpause()

                if shop_open and event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                    if event.key == pygame.K_1:
                        sell_item_for_tokens(ITEM_GRAIN, GRAIN_SELL_VALUE, sell_all=False)
                    elif event.key == pygame.K_2:
                        sell_item_for_tokens(ITEM_GRAIN, GRAIN_SELL_VALUE, sell_all=True)
                    elif event.key == pygame.K_3:
                        sell_item_for_tokens(ITEM_ANIMAL_BYPRODUCT, ANIMAL_BYPRODUCT_SELL_VALUE, sell_all=False)
                    elif event.key == pygame.K_4:
                        sell_item_for_tokens(ITEM_ANIMAL_BYPRODUCT, ANIMAL_BYPRODUCT_SELL_VALUE, sell_all=True)
                # DISCRETE movement
                if (not pause_open) and (not workshop_open) and (not panel_focus) and shift_held:
                    if event.key in MOVE_KEYS:
                        do_step(MOVE_KEYS[event.key], step_cost=1)
        if shop_open or workshop_open:
            if music_channel.get_busy():
                music_channel.pause()

            if not shop_channel.get_busy():
                shop_channel.play(shop_music, loops=-1)

        else:
            if shop_channel.get_busy():
                shop_channel.stop()

            if music_channel.get_busy():
                music_channel.unpause()
            else:
                music_channel.play(game_music, loops=-1)
            # Continuous movement
            keys = pygame.key.get_pressed()

        if not pause_open:
            on_workshop = (get_tile(player.x, player.y) == TILE_WORKSHOP)
            if on_workshop and not was_on_workshop:
                workshop_open = True
                panel_focus = False
                mining = None
            was_on_workshop = on_workshop

            on_shop = (get_tile(player.x, player.y) == TILE_SHOP)
            if on_shop and not was_on_shop:
                shop_open = True
                panel_focus = False
                mining = None
            was_on_shop = on_shop

            if workshop_open or shop_open or panel_focus:
                mining = None

            for k, d in AIM_KEYS.items():
                if keys[k]:
                    player.aim_dir = d
                    if d in ("LEFT", "RIGHT"):
                        player.side_dir = d

            move_dir: Optional[str] = None
            if (not workshop_open) and (not shop_open) and (not panel_focus) and (not shift_held):
                for k, d in MOVE_KEYS.items():
                    if keys[k]:
                        move_dir = d
                        break

            if (not workshop_open) and (not panel_focus) and (not shift_held) and move_dir and step_timer >= current_step_cooldown():
                step_timer = 0.0
                do_step(move_dir, step_cost=1)

        # Refuel
        if not pause_open and not workshop_open:
            autofill_fuel_on_door()

        # Camera
        cam_x = clamp(player.x - view_w // 2, 0, WORLD_W - view_w)
        cam_y = clamp(player.y - view_h // 2, 0, WORLD_H - view_h)

        # ----------------------------
        # Draw
        # ----------------------------
        screen.fill(BG)

        grid_rect = pygame.Rect(grid_origin_x, grid_origin_y, grid_draw_w, grid_draw_h)

        pygame.draw.rect(screen, BORDER, grid_rect, 2)

        for vy in range(view_h):
            wy = cam_y + vy
            for vx in range(view_w):
                wx = cam_x + vx
                tile = get_tile(wx, wy)

                # SKY LAYER
                if wy < SURFACE_Y:
                    # only allow stars in upper part of sky
                    if wy < SURFACE_Y - 5:
                        if is_star_at(wx, wy):

                            cell_rect = pygame.Rect(
                                grid_origin_x + vx * cell_w,
                                grid_origin_y + vy * cell_h,
                                cell_w,
                                cell_h
                            )

                            brightness = get_star_brightness(wx, wy, pygame.time.get_ticks() / 1000.0)
                            color = (brightness, brightness, brightness)
                            draw_text_centered(screen, font, "*", color, cell_rect)

                    continue
                
                
                cell_rect = pygame.Rect(
                    grid_origin_x + vx * cell_w,
                    grid_origin_y + vy * cell_h,
                    cell_w, cell_h
                )
                pygame.draw.rect(screen, (20, 22, 30), cell_rect, 1)

                if not explored[wy][wx]:
                    continue

                display = tile_to_display(tile)
                if display.strip():
                    color = FONT_COLORS.get(tile, FG)
                    if tile == TILE_COAL:
                        draw_outlined_text_centered(screen, font, display, color, (245, 245, 245), cell_rect, outline_px=1)
                    elif tile == TILE_URANIUM:
                        draw_outlined_text_centered(screen, font, display, color, color, cell_rect, outline_px=1)
                    elif tile == TILE_DIAMOND:
                        draw_outlined_text_centered(screen, font, display, color, color, cell_rect, outline_px=1)
                    else:
                        draw_text_centered(screen, font, display, color, cell_rect)

        # Player
        px = player.x - cam_x
        py = player.y - cam_y
        if 0 <= px < view_w and 0 <= py < view_h and explored[player.y][player.x]:
            cell_rect = pygame.Rect(
                grid_origin_x + px * cell_w,
                grid_origin_y + py * cell_h,
                cell_w, cell_h
            )
            d = player.aim_dir
            side = player.side_dir
            if d == "RIGHT":
                sprite = "@>"
            elif d == "LEFT":
                sprite = "<@"
            elif d == "UP":
                sprite = "@^" if side == "RIGHT" else "^@"
            elif d == "DOWN":
                sprite = "@v" if side == "RIGHT" else "v@"
            else:
                sprite = "@>"
            draw_text_centered(screen, font, sprite, (255, 240, 200), cell_rect)

        # Mining bar
        if mining:
            tx, ty = mining.target
            mx, my = tx - cam_x, ty - cam_y
            if 0 <= mx < view_w and 0 <= my < view_h:
                cell_rect = pygame.Rect(
                    grid_origin_x + mx * cell_w,
                    grid_origin_y + my * cell_h,
                    cell_w, cell_h
                )
                frac = max(0.0, min(1.0, mining.progress / mining.required if mining.required > 0 else 1.0))
                bar_w = int(cell_w * frac)
                bar_rect = pygame.Rect(cell_rect.left, cell_rect.bottom - 4, bar_w, 4)
                pygame.draw.rect(screen, (120, 200, 120), bar_rect)

        # ----------------------------
        # Right Panel
        # ----------------------------
        panel_x = screen_w - PANEL_W
        panel_y = 0
        panel_h = screen_h - HUD_H
        panel_rect = pygame.Rect(panel_x, panel_y, PANEL_W, panel_h)

        pygame.draw.rect(screen, (8, 8, 10), panel_rect)
        pygame.draw.rect(screen, BORDER, panel_rect, 2)

        title = "PANEL" + (" [ACTIVE]" if panel_focus else "")
        title_col = TERM_FG if panel_focus else TERM_DIM
        screen.blit(menu_font.render(title, True, title_col), (panel_x + PANEL_PAD, panel_y + PANEL_PAD))

        rows = panel_rows()
        start_y = panel_y + PANEL_PAD + 60
        line_h = menu_font_small.get_height() + 4

        if rows:
            panel_selected = clamp(panel_selected, 0, len(rows) - 1)

        comm_reserved_h = 170
        max_lines = (panel_h - (start_y - panel_y) - comm_reserved_h) // line_h
        scroll = 0
        if rows and panel_selected >= max_lines:
            scroll = panel_selected - max_lines + 1

        for i in range(min(len(rows) - scroll, max_lines)):
            idx = i + scroll
            label, val = rows[idx]
            y = start_y + i * line_h

            is_sel = panel_focus and (idx == panel_selected) and (label != "" or val != "")
            if is_sel:
                hi_rect = pygame.Rect(panel_x + 8, y - 1, PANEL_W - 16, line_h)
                pygame.draw.rect(screen, (18, 28, 22), hi_rect)
                pygame.draw.rect(screen, (40, 120, 70), hi_rect, 1)

            col = TERM_FG if is_sel else TERM_DIM
            img_l = menu_font_small.render(label, True, col)
            screen.blit(img_l, (panel_x + PANEL_PAD, y))
            if val:
                img_r = menu_font_small.render(val, True, col)
                screen.blit(img_r, (panel_x + PANEL_W - PANEL_PAD - img_r.get_width(), y))
        #
        # Comm Channel
        #

        comm_h = 150
        comm_x = panel_x + PANEL_PAD
        comm_y = panel_y + panel_h - comm_h - PANEL_PAD
        comm_w = PANEL_W - PANEL_PAD * 2

        comm_rect = pygame.Rect(comm_x, comm_y, comm_w, comm_h)
        pygame.draw.rect(screen, (5, 8, 7), comm_rect)
        pygame.draw.rect(screen, TERM_DIM, comm_rect, 1)

        header_img = menu_font_small.render("COMM CHANNEL", True, TERM_FG)
        screen.blit(header_img, (comm_x + 8, comm_y + 6))

        line_y = comm_y + 28
        line_h = menu_font_small.get_height() + 2

        visible_msgs = comm_messages[-5:]

        if not visible_msgs:
            visible_msgs = ["No transmissions."]

        for msg in visible_msgs:
            img = menu_font_small.render("> " + msg, True, TERM_DIM)
            screen.blit(img, (comm_x + 8, line_y))
            line_y += line_h

        # ----------------------------
        # HUD
        # ----------------------------
        hud_top = screen_h - HUD_H
        hud_rect = pygame.Rect(0, hud_top, screen_w, HUD_H)
        pygame.draw.rect(screen, (15, 16, 24), hud_rect)
        pygame.draw.line(screen, BORDER, (0, hud_top), (screen_w, hud_top), 2)

        hud_line = f"Depth: {max(0, player.y - SURFACE_Y)}/{WORLD_H_LAYERS}    Drill Lv: {drill_level}    Fuel: {fuel_level}/{fuel_capacity} Tokens: {tokens}"
        screen.blit(hud_font.render(hud_line, True, HUD), (10, hud_top + 8))

        bar_x = 10
        bar_y = hud_top + 34
        bar_w = max(120, grid_px_w - 20)
        bar_h = 16
        fuel_frac = (fuel_level / fuel_capacity) if fuel_capacity > 0 else 0.0
        draw_bar(screen, pygame.Rect(bar_x, bar_y, bar_w, bar_h), fuel_frac)

        if toast_text:
            screen.blit(hud_font.render(toast_text, True, (240, 210, 120)), (bar_x + bar_w + 14, bar_y - 2))

        # ----------------------------
        # Workshop menu
        # ----------------------------
        if workshop_open:
            game_w = screen_w - PANEL_W
            game_h = screen_h - HUD_H

            overlay = pygame.Surface((game_w, game_h), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            screen.blit(overlay, (0, 0))

            box_w, box_h = int(screen_w * 0.66), int(screen_h * 0.62)
            box_x = ((screen_w - PANEL_W) - box_w) // 2
            box_y = ((screen_h - HUD_H) - box_h) // 2
            pygame.draw.rect(screen, TERM_BG, (box_x, box_y, box_w, box_h))
            pygame.draw.rect(screen, TERM_DIM, (box_x, box_y, box_w, box_h), 2)

            comb = combined_inventory()

            def upgrade_line(num: int, name: str, cur: int, cap: int, cost: dict) -> str:
                nxt = cur + 1 if cur < cap else cur
                if cur >= cap:
                    return f"[{num}] {name}: MAX"
                return f"[{num}] {name}: Lv {cur} -> {nxt}   Cost: {fmt_cost(cost)}"

            def one_time_line(num: int, name: str, purchased: bool, cost: dict) -> str:
                if purchased:
                    return f"[{num}] {name}: PURCHASED"
                return f"[{num}] {name}: Cost: {fmt_cost(cost)}"

            tab_line = f"[LEFT/RIGHT] Tabs: {'[UPGRADES]' if workshop_tab == 'UPGRADES' else ' UPGRADES '}   {'[STRUCTURES]' if workshop_tab == 'STRUCTURES' else ' STRUCTURES '}"

            if workshop_tab == "UPGRADES":
                lines = [
                    "WORKSHOP ($)   (Press E to exit)",
                    tab_line,
                    "",
                    f"[1] Fertilizer: Cost: {fmt_cost(FERTILIZER_COST)}   Owned: {inventory.get(FERTILIZER, 0)}",
                    "",
                    upgrade_line(2, "Drill", drill_level, MAX_LEVEL, DRILL_UPGRADE_COSTS.get(drill_level, {})),
                    upgrade_line(3, "Fuel Tank (+100 capacity)", fuel_tank_level, MAX_LEVEL, FUEL_UPGRADE_COSTS.get(fuel_tank_level, {})),
                    upgrade_line(4, "Engine (speed)", engine_level, MAX_LEVEL, ENGINE_UPGRADE_COSTS.get(engine_level, {})),
                    upgrade_line(5, "Storage (+25)", storage_level, MAX_LEVEL, STORAGE_UPGRADE_COSTS.get(storage_level, {})),
                    ]
            else:
                lines = [
                    "WORKSHOP ($)   (Press E to exit)",
                    tab_line,
                    "",
                    structure_line(1, "Grain Farm", GRAIN_FARM_COST),
                    structure_line(2, "Animal Farm", ANIMAL_FARM_COST),
                                        "",
                    upgrade_line(3,"Upgrade Reserve",reserve_level,RESERVE_MAX_LEVEL,RESERVE_UPGRADE_COSTS.get(reserve_level, {}) ),
                    f"Reserve Capacity: {total_reserve_count(reserve)}/{reserve_capacity}",
                    "",
                    f"Built Grain Farms: {count_farms('grain')}",
                    f"Built Animal Farms: {count_farms('animal')}",
                    "",
                    "Production Rates:",
                    "  Grain Farm: +10 Grain per minute",
                    "  Animal Farm: +10 Animal Byproduct per minute, -8 Grain per minute",
                    "",
                    "Placement: each new farm is 2 tiles left of the previous one.",
                ]

            cy = box_y + 14
            for i, ln in enumerate(lines):
                fnt = menu_font if i == 0 else menu_font_small
                col = TERM_FG if i in (0, 1) else TERM_DIM
                img = fnt.render(ln, True, col)
                screen.blit(img, (box_x + 14, cy))
                cy += img.get_height() + 3

            if workshop_msg:
                msg_img = menu_font.render(workshop_msg, True, TERM_WARN)
                screen.blit(msg_img, (box_x + 14, box_y + box_h - 42))

        #
        # Shop Menu
        #

        if shop_open:
            game_w = screen_w - PANEL_W
            game_h = screen_h - HUD_H

            overlay = pygame.Surface((game_w, game_h), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            screen.blit(overlay, (0, 0))

            box_w, box_h = int(screen_w * 0.66), int(screen_h * 0.62)
            box_x = ((screen_w - PANEL_W) - box_w) // 2
            box_y = ((screen_h - HUD_H) - box_h) // 2
            pygame.draw.rect(screen, TERM_BG, (box_x, box_y, box_w, box_h))
            pygame.draw.rect(screen, TERM_DIM, (box_x, box_y, box_w, box_h), 2)

            comb = combined_inventory()

            lines = [
                "SHOP ($)   (Press E to exit)",
                "",
                f"Tokens: {tokens}",
                "",
                f"[1] Sell 1 Grain               +{GRAIN_SELL_VALUE} Token",
                f"[2] Sell All Grain             Owned: {comb.get(ITEM_GRAIN, 0)}",
                f"[3] Sell 1 Animal Byproduct    +{ANIMAL_BYPRODUCT_SELL_VALUE} Tokens",
                f"[4] Sell All Animal Byproduct  Owned: {comb.get(ITEM_ANIMAL_BYPRODUCT, 0)}",
            ]

            cy = box_y + 14
            for i, ln in enumerate(lines):
                fnt = menu_font if i == 0 else menu_font_small
                col = TERM_FG if i == 0 else TERM_DIM
                img = fnt.render(ln, True, col)
                screen.blit(img, (box_x + 14, cy))
                cy += img.get_height() + 3

            if shop_msg:
                msg_img = menu_font.render(shop_msg, True, TERM_WARN)
                screen.blit(msg_img, (box_x + 14, box_y + box_h - 42))

        # ----------------------------
        # Pause overlay
        # ----------------------------
        if pause_open:
            overlay = pygame.Surface((screen_w, screen_h), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            screen.blit(overlay, (0, 0))

            box_w = int(screen_w * 0.46)
            box_h = int(screen_h * 0.38)
            box_x = (screen_w - box_w) // 2
            box_y = (screen_h - box_h) // 2
            pygame.draw.rect(screen, TERM_BG, (box_x, box_y, box_w, box_h))
            pygame.draw.rect(screen, TERM_DIM, (box_x, box_y, box_w, box_h), 2)

            lines = ["PAUSE", ""] + [(("> " if i == pause_selected else "  ") + item) for i, item in enumerate(pause_items)]
            cy = box_y + 14
            for i, ln in enumerate(lines):
                fnt = menu_font if i == 0 else menu_font_small
                col = TERM_FG if ln.startswith(">") or i == 0 else TERM_DIM
                img = fnt.render(ln, True, col)
                screen.blit(img, (box_x + 14, cy))
                cy += img.get_height() + 3

        pygame.display.flip()

        if return_to_title:
            music_channel.stop()
            shop_channel.stop()
            pygame.mixer.music.stop()
            main()
            return

    pygame.quit()
    sys.exit()
    stop_music()

if __name__ == "__main__":
    main()