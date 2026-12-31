"""Supported devices.

The code of this package doesn't depend on Home Assistant.
"""

from .chunmi.cooker.c301 import C301
from .chunmi.cooker.cmwy3 import Cmwy3
from .chunmi.cooker.cmwy4 import Cmwy4
from .chunmi.cooker.eh1 import Eh1
from .chunmi.cooker.eh3 import Eh3
from .chunmi.cooker.eh402 import Eh402
from .chunmi.cooker.interface import Cooker
from .chunmi.cooker.k1pro1 import K1Pro1
from .chunmi.cooker.naeg1 import Naeg1
from .chunmi.cooker.najpn1 import Najpn1
from .chunmi.cooker.normal1 import Normal1
from .chunmi.cooker.normal2 import Normal2
from .chunmi.cooker.normal3 import Normal3
from .chunmi.cooker.normal4 import Normal4
from .chunmi.cooker.normal5 import Normal5
from .chunmi.cooker.normalcd1 import Normalcd1
from .chunmi.cooker.normalcd2 import NormalCd2
from .chunmi.cooker.press1 import Press1
from .chunmi.cooker.press2 import Press2
from .chunmi.cooker.r2 import R2
from .chunmi.cooker.r401 import R401
from .chunmi.cooker.wy3 import Wy3
from .chunmi.cooker.wy4 import Wy4
from .chunmi.cooker.zwz02 import Zwz02
from .chunmi.ihcooker.chefnic import Chefnic
from .chunmi.ihcooker.eg1 import Eg1
from .chunmi.ihcooker.exp1 import Exp1
from .chunmi.ihcooker.hk1 import Hk1
from .chunmi.ihcooker.korea1 import Korea1
from .chunmi.ihcooker.tw1 import Tw1
from .chunmi.ihcooker.v1 import IhCookerV1
from .chunmi.ihcooker.v2 import IhCookerV2
from .chunmi.pre_cooker.eh1 import PreEh1
from .chunmi.pre_cooker.mini1 import PreMini1
from .imibar.cooker.mbihr3 import Mbihr3
from .xiaomi.cooker.cmc301 import Cmc301
from .xiaomi.cooker.cmk7 import Cmk7

_COOKERS: tuple[type[Cooker], ...] = (
    Press1,
    Press2,
    Normal1,
    Normal2,
    Normal3,
    Normal4,
    Normal5,
    Najpn1,
    Naeg1,
    Normalcd1,
    NormalCd2,
    K1Pro1,
    Exp1,
    IhCookerV1,
    IhCookerV2,
    Hk1,
    Tw1,
    Eg1,
    Korea1,
    Chefnic,
    Mbihr3,
    Eh402,
    PreEh1,
    PreMini1,
    Eh1,
    Eh3,
    C301,
    Wy3,
    Wy4,
    Cmwy3,
    Cmwy4,
    Cmk7,
    Cmc301,
    R2,
    R401,
    Zwz02,
)
COOKERS: dict[str, type[Cooker]] = {
    model: cooker for cooker in _COOKERS for model in cooker._supported_models
}
