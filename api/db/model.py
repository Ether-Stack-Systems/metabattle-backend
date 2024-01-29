from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from api.db.base_entity import BaseEntity
from api.util import get_uuid


@dataclass_json
@dataclass
class AuthVerification:
    algo_address: str
    verification_code: str
    sign_txid: str | None = None

    id: str = field(default_factory=get_uuid)
    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)


@dataclass_json
@dataclass
class Player(BaseEntity['Player']):
    name: str
    algo_address: str

    coins: float = 0
    exp: float = 0
    elo_rating: float = 1000

    pve_count: int = 0
    pve_won: int = 0
    pvp_count: int = 0
    pvp_won: int = 0
    meta_tokens_won: int = 0

    auth_token: str | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)
