from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from api.database.model.pve_battles import PveBattleInfo
from api.process.metapunks import MetapunkInfo
from core.classes.db import BaseEntity


@dataclass_json
@dataclass
class MetaRewardInfo:
    id: str
    amount: float
    created: datetime


@dataclass_json
@dataclass
class PlayerInfo:
    id: str
    meta_opted_in: bool
    pve_count: int
    pve_won: int
    metapunks: list[MetapunkInfo] = field(default_factory=list)
    name: str | None = None
    delay_before_next_pve_seconds: int | None = None
    current_pve_battle: PveBattleInfo | None = None
    pve_delay_seconds: int | None = None
    pending_rewards: list[MetaRewardInfo] = field(default_factory=list)


@dataclass_json
@dataclass
class Player(BaseEntity['Player']):
    id: str
    name: str | None = None
    meta_opted_in: bool = False
    metapunks: list[MetapunkInfo] = field(default_factory=list)

    auth_token: str | None = None
    current_pve_battle: PveBattleInfo | None = None
    pending_rewards: list[MetaRewardInfo] = field(default_factory=list)

    pve_count: int = 0
    pve_won: int = 0
    meta_earned: float = 0

    day_id: int | None = None
    day_battle_count: int | None = None
    pve_delay_seconds: int | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)

    @property
    def show_name(self) -> str:
        return self.name or self.id

    def to_info(self) -> PlayerInfo:
        return PlayerInfo(
            id=self.id,
            name=self.name,
            meta_opted_in=self.meta_opted_in,
            pve_count=self.pve_count,
            pve_won=self.pve_won,
            metapunks=self.metapunks,
            delay_before_next_pve_seconds=self.pve_delay_seconds,
            current_pve_battle=self.current_pve_battle,
            pve_delay_seconds=self.pve_delay_seconds,
            pending_rewards=self.pending_rewards
        )
