from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from dataclasses_json import dataclass_json

from api.blockchain.model import MetaBetInfo
from api.classes.base_entity import BaseEntity
from api.util import get_uuid


PC_ID = 'pc'


class Move(str, Enum):
    ROCK = 'rock'
    PAPER = 'paper'
    SCISSORS = 'scissors'
    LIZARD = 'lizard'
    SPOCK = 'spock'


class RoundResult(str, Enum):
    WIN = 'win'
    LOSE = 'lose'
    DRAW = 'draw'

    @property
    def earned_points(self) -> int:
        return 1 if self == self.WIN else 0


class BattleResult(str, Enum):
    WIN = 'win'
    LOSE = 'lose'


ALL_MOVES = list(Move)

# key move beats values [...]
WIN_RULES = {
    Move.ROCK: [Move.SCISSORS, Move.LIZARD],
    Move.PAPER: [Move.ROCK, Move.SPOCK],
    Move.SCISSORS: [Move.PAPER, Move.LIZARD],
    Move.LIZARD: [Move.PAPER, Move.SPOCK],
    Move.SPOCK: [Move.ROCK, Move.SCISSORS],
}


def get_round_result(player_move: Move, opponent_move: Move) -> RoundResult:
    if player_move == opponent_move:
        return RoundResult.DRAW
    if opponent_move in WIN_RULES[player_move]:
        return RoundResult.WIN
    return RoundResult.LOSE


def get_winner_id(p1_id: str, p1_move: Move, p2_id: str, p2_move: Move) -> str | None:
    if p1_move == p2_move:
        return None
    if p2_move in WIN_RULES[p1_move]:
        return p1_id
    return p2_id


@dataclass_json
@dataclass
class BattleRound:
    p1_move: Move
    p2_move: Move
    p1_score: int
    p2_score: int
    winner_id: str | None = None


@dataclass_json
@dataclass
class BattleEnd:
    winner_id: str
    p1_score: int
    p2_score: int
    meta_earned: float | None = None


@dataclass_json
@dataclass
class BattleMetaBet:
    amount: float
    p1_bet_id: str | None
    p2_bet_id: str | None


@dataclass_json
@dataclass
class Battle(BaseEntity['Battle']):
    p1_id: str
    p2_id: str
    max_score: int
    meta_bet: BattleMetaBet | None = None

    rounds: list[BattleRound] = field(default_factory=list)
    result: BattleEnd | None = None

    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=get_uuid)

    @property
    def winner_id(self) -> str | None:
        if self.result is not None:
            return self.result.winner_id
        return None

    def is_ended(self) -> bool:
        return self.result is not None

    def has_started(self) -> bool:
        return len(self.rounds) > 0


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
    meta_bet: MetaBetInfo | None = None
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

    def to_info(self) -> PveBattleInfo:
        return PveBattleInfo(
            id=self.id,
            max_score=self.max_score,
            meta_prize_amount=self.meta_prize_amount,
            meta_bet=self.meta_bet,
            rounds=self.rounds,
            end=self.end
        )


def battle_round_to_pve_round(battle_round: BattleRound) -> PveRound:
    return PveRound(
        move=battle_round.p1_move,
        pc_move=battle_round.p2_move,
        score=battle_round.p1_score,
        pc_score=battle_round.p2_score,
        result=get_round_result(battle_round.p1_move, battle_round.p2_move)
    )


def battle_end_to_pve_end(result: BattleEnd | None) -> PveEnd | None:
    if result is None:
        return None
    return PveEnd(
        result=BattleResult.LOSE if result.winner_id == PC_ID else BattleResult.WIN,
        score=result.p1_score,
        pc_score=result.p2_score,
        meta_earned=result.meta_earned
    )


def dict_to_pve_battle(data: dict) -> PveBattle:
    return PveBattle(
        id=data['id'],
        player_id=data['player_id'],
        max_score=data['max_score'],
        meta_prize_amount=data['meta_prize_amount'],
        meta_bet=data['meta_bet'],
        rounds=[PveRound.from_dict(r) for r in data['rounds']],
        end=data['end']
    )