from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from core.classes.db import BaseEntity
from core.util import get_uuid


@dataclass_json
@dataclass
class MetaReward(BaseEntity['MetaReward']):
    player_id: str
    amount: float
    battle_id: str
    txid: str | None = None
    bet_id: str | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)


@dataclass_json
@dataclass
class MetaBetInfo:
    id: str
    amount_micros: int
    amount: float
    pay_txid: str | None = None


@dataclass_json
@dataclass
class MetaBet(BaseEntity['MetaBet']):
    player_id: str
    amount: float
    amount_micros: int
    pay_txid: str | None = None
    battle_id: str | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)

    def to_info(self) -> MetaBetInfo:
        return MetaBetInfo(
            id=self.id,
            amount_micros=self.amount_micros,
            amount=self.amount,
            pay_txid=self.pay_txid
        )
