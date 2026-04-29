python
import pytest

# Mock constants for testing
TILE_COAL = "coal"
TILE_IRON = "iron"
ITEM_GRAIN = "grain"
ITEM_ANIMAL_BYPRODUCT = "byp"

# --- Sample functions (you should import from your game instead) ---

def can_afford(cost, inventory):
    return all(inventory.get(k, 0) >= v for k, v in cost.items())

def combined_inventory(inv, reserve):
    result = dict(inv)
    for k, v in reserve.items():
        result[k] = result.get(k, 0) + v
    return result

def reserve_space_left(reserve, capacity):
    return max(0, capacity - sum(reserve.values()))

def deposit(inventory, reserve, capacity):
    for k in list(inventory.keys()):
        space = reserve_space_left(reserve, capacity)
        if space <= 0:
            break
        amt = min(inventory[k], space)
        reserve[k] = reserve.get(k, 0) + amt
        inventory[k] -= amt
    return inventory, reserve

# --- TESTS ---

def test_can_afford_true():
    inv = {TILE_COAL: 10}
    cost = {TILE_COAL: 5}
    assert can_afford(cost, inv)

def test_can_afford_false():
    inv = {TILE_COAL: 3}
    cost = {TILE_COAL: 5}
    assert not can_afford(cost, inv)

def test_combined_inventory():
    inv = {TILE_COAL: 5}
    reserve = {TILE_COAL: 10}
    result = combined_inventory(inv, reserve)
    assert result[TILE_COAL] == 15

def test_reserve_capacity_limit():
    reserve = {TILE_COAL: 90}
    capacity = 100
    assert reserve_space_left(reserve, capacity) == 10

def test_deposit_respects_capacity():
    inventory = {TILE_COAL: 50}
    reserve = {TILE_COAL: 80}
    capacity = 100

    inventory, reserve = deposit(inventory, reserve, capacity)

    assert reserve[TILE_COAL] == 100
    assert inventory[TILE_COAL] == 30