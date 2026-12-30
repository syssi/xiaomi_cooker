"""Names and descriptions of the cooking stages."""

_PREHEAT = ("Preheating", "Warms up gently to soften the rice.")
_ABSORB_WATER = ("Soaking", "The rice absorbs water.")
_BOILING = ("Boiling", "Cooks at high heat.")
_STEAMING = ("Steaming", "Keep the water boiling to steam the food.")
_SLOW_FIRE = ("Simmering", "Cooks gently at low heat.")
_GELATINIZATION = ("High heat", "Hot steam finishes the grains.")
_FINISHED = ("Cooking finished", "")

# The stage 9 was never observed
COOKING_STAGES = {
    0: _PREHEAT,
    1: _ABSORB_WATER,
    2: _ABSORB_WATER,
    3: _BOILING,
    4: _BOILING,
    5: _BOILING,
    6: _BOILING,
    7: _GELATINIZATION,
    8: _STEAMING,
    10: _SLOW_FIRE,
    11: _SLOW_FIRE,
    16: _FINISHED,
    17: _FINISHED,
    18: _FINISHED,
}

COOKING_STAGES_MULTI = {
    1: _PREHEAT,
    2: _ABSORB_WATER,
    3: _BOILING,
    4: _BOILING,
    5: _BOILING,
    6: _BOILING,
    7: _GELATINIZATION,
    9: _SLOW_FIRE,
    10: _SLOW_FIRE,
}

UNKNOWN_STAGE = ("Unknown stage", "")
