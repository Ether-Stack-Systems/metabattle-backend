from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from api.classes.base_entity import BaseEntity
from api.game.model import PveBattleInfo
from api.util import get_uuid


@dataclass_json
@dataclass
class AuthVerification(BaseEntity['AuthVerification']):
    algo_address: str
    verification_code: str
    sign_txid: str | None = None
    auth_token: str | None = None

    id: str = field(default_factory=get_uuid)
    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)


@dataclass_json
@dataclass
class PlayerInfo:
    id: str
    meta_opted_in: bool
    pve_count: int
    pve_won: int
    metapunk_ids: list[int] = field(default_factory=list)
    name: str | None = None
    delay_before_next_pve_seconds: int | None = None
    current_battle_id: str | None = None
    current_pve_battle: PveBattleInfo | None = None
    pve_delay_seconds: int | None = None


@dataclass_json
@dataclass
class Player(BaseEntity['Player']):
    id: str
    name: str | None = None
    meta_opted_in: bool = False
    metapunk_ids: list[int] = field(default_factory=list)

    auth_token: str | None = None
    # TODO: remove after migration to current_pve_battle
    current_battle_id: str | None = None
    current_pve_battle: PveBattleInfo | None = None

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
            metapunk_ids=self.metapunk_ids,
            delay_before_next_pve_seconds=self.pve_delay_seconds,
            current_battle_id=self.current_battle_id,
            current_pve_battle=self.current_pve_battle,
            pve_delay_seconds=self.pve_delay_seconds
        )


@dataclass_json
@dataclass
class MetapunkBattle(BaseEntity['MetapunkBattle']):
    player_id: str
    metapunk_id: int
    battle_id: str

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)
