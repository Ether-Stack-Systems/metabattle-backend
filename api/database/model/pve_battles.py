from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from api.database.model.battles import Move, RoundResult, BattleResult
from api.database.model.rewards import MetaBetInfo
from core.classes.db import BaseEntity
from core.util import get_uuid


@dataclass_json
@dataclass
class PveRound:
    move: Move
    pc_move: Move
    result: RoundResult
    score: int
    pc_score: int


@dataclass_json
@dataclass
class PveEnd:
    result: BattleResult
    score: int
    pc_score: int
    meta_earned: float | None = None


@dataclass_json
@dataclass
class PveBattleInfo:
    id: str
    max_score: int
    meta_prize_amount: float
    battle_id: str | None = None  # TODO: remove after migration
    meta_bet: MetaBetInfo | None = None
    score: int = 0
    pc_score: int = 0
    rounds: list[PveRound] = field(default_factory=list)
    end: PveEnd | None = None


@dataclass_json
@dataclass
class PveBattle(BaseEntity['PveBattle']):
    player_id: str
    max_score: int
    meta_prize_amount: float
    meta_bet: MetaBetInfo | None = None

    rounds: list[PveRound] = field(default_factory=list)
    end: PveEnd | None = None

    id: str = field(default_factory=get_uuid)
    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)

    @property
    def meta_bet_id(self) -> str | None:
        return self.meta_bet.id if self.meta_bet is not None else None

    def has_started(self) -> bool:
        return len(self.rounds) > 0

    def is_ended(self) -> bool:
        return self.end is not None

    def player_won(self) -> bool:
        return self.end is not None and self.end.result == BattleResult.WIN

    def to_info(self) -> PveBattleInfo:
        if len(self.rounds) == 0:
            score, pc_score = 0, 0
        else:
            score, pc_score = self.rounds[-1].score, self.rounds[-1].pc_score
        return PveBattleInfo(
            id=self.id,
            max_score=self.max_score,
            meta_prize_amount=self.meta_prize_amount,
            meta_bet=self.meta_bet,
            battle_id=self.id,  # TODO: remove after migration
            score=score,
            pc_score=pc_score,
            rounds=self.rounds,
            end=self.end
        )
