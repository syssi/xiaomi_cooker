"""Names of the cooking stages. The texts are part of the translations."""

_PREHEATING = "preheating"
_SOAKING = "soaking"
_BOILING = "boiling"
_HIGH_HEAT = "high_heat"
_STEAMING = "steaming"
_SIMMERING = "simmering"
_FINISHED = "finished"

# Stages which are explained by a description. The other names are sufficient.
DESCRIBED_STAGES = (
    _PREHEATING,
    _SOAKING,
    _BOILING,
    _HIGH_HEAT,
    _STEAMING,
    _SIMMERING,
)

# The stage 9 was never observed
COOKING_STAGES = {
    0: _PREHEATING,
    1: _SOAKING,
    2: _SOAKING,
    3: _BOILING,
    4: _BOILING,
    5: _BOILING,
    6: _BOILING,
    7: _HIGH_HEAT,
    8: _STEAMING,
    10: _SIMMERING,
    11: _SIMMERING,
    16: _FINISHED,
    17: _FINISHED,
    18: _FINISHED,
}

COOKING_STAGES_MULTI = {
    1: _PREHEATING,
    2: _SOAKING,
    3: _BOILING,
    4: _BOILING,
    5: _BOILING,
    6: _BOILING,
    7: _HIGH_HEAT,
    9: _SIMMERING,
    10: _SIMMERING,
}
