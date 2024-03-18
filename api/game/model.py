from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from dataclasses_json import dataclass_json

from api.classes.base_entity import BaseEntity
from api.util import get_uuid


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


ALL_MOVES = list(Move)

# key move beats values [...]
WIN_RULES = {
    Move.ROCK: [Move.SCISSORS, Move.LIZARD],
    Move.PAPER: [Move.ROCK, Move.SPOCK],
    Move.SCISSORS: [Move.PAPER, Move.LIZARD],
    Move.LIZARD: [Move.PAPER, Move.SPOCK],
    Move.SPOCK: [Move.ROCK, Move.SCISSORS],
}


def get_result(player_move: Move, opponent_move: Move) -> RoundResult:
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
class BattleResult:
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
    result: BattleResult | None = None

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
