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
class TxData:
    amount_micros: int
    asa_id: int
    receiver_address: str
    note: str | None = None


@dataclass_json
@dataclass
class MetaBetInfo:
    id: str
    amount: float
    tx_data: TxData
    txid: str | None = None
    fee_amount: float | None = None


@dataclass_json
@dataclass
class MetaBet(BaseEntity['MetaBet']):
    player_id: str
    amount: float
    tx_data: TxData
    fee_amount: float | None = None
    battle_id: str | None = None
    txid: str | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)

    @property
    def total_amount(self) -> float:
        return self.amount - (self.fee_amount or 0)

    def to_info(self) -> MetaBetInfo:
        return MetaBetInfo(
            id=self.id,
            amount=self.amount,
            tx_data=self.tx_data,
            txid=self.txid,
            fee_amount=self.fee_amount
        )
