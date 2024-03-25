from dataclasses import dataclass

from api.util import EnumPro


class ErrorCode(str, EnumPro):
    BATTLE_STARTED = 'BATTLE_STARTED'


@dataclass
class MetaException(Exception):
    msg: str


class MetaExceptions:
    BATTLE_STARTED = MetaException(ErrorCode.BATTLE_STARTED)
