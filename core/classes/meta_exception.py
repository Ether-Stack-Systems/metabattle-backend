from dataclasses import dataclass
from enum import Enum


class ErrorCode(str, Enum):
    BATTLE_STARTED = 'BATTLE_STARTED'

    TX_NOT_FOUND = 'TX_NOT_FOUND'
    INVALID_TX = 'INVALID_TX'
    TX_ALREADY_RECORDED = 'TX_ALREADY_RECORDED'

    REWARD_ALREADY_PAID = 'REWARD_ALREADY_PAID'

    UNKNOWN = 'UNKNOWN'


@dataclass
class MetaError(Exception):
    code: ErrorCode
    message: str | None = None


class MetaExceptions:
    BATTLE_STARTED = MetaError(ErrorCode.BATTLE_STARTED)
