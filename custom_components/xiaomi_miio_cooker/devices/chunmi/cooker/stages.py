"""Names and descriptions of the cooking stages."""

_PREHEAT = (
    "Quickly preheat",
    "Increase temperature in a controlled manner to soften rice",
)
_ABSORB_WATER = (
    "Absorb water at moderate temp.",
    "Increase temperature steadily and let rice absorb enough water to provide full grains and a taste of fragrance and sweetness.",
)
_BOILING = (
    "Operate at full load to boil rice",
    "Keep heating at high temperature. Let rice to receive thermal energy uniformly.",
)
_STEAMING = ("Steaming", "Keep the water boiling to steam the food.")
_SLOW_FIRE = (
    "Cook rice over a slow fire",
    "Keep rice warm uniformly to lock lateral heat inside. So the rice will get gelatinized sufficiently.",
)
_GELATINIZATION = (
    "High temperature gelatinization",
    "High-temperature steam generates crystal clear rice grains and saves its original sweet taste.",
)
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
    7: ("Ultra high", _GELATINIZATION[1]),
    9: _SLOW_FIRE,
    10: _SLOW_FIRE,
}

UNKNOWN_STAGE = ("Unknown stage", "")
