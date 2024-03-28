from enum import Enum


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
    TIMEOUT = 'timeout'

    @property
    def earned_points(self) -> int:
        return 1 if self == self.WIN else 0


class BattleResult(str, Enum):
    WIN = 'win'
    LOSE = 'lose'
    TIMEOUT = 'timeout'


ALL_MOVES = list(Move)

# key move beats values [...]
WIN_RULES = {
    Move.ROCK: [Move.SCISSORS, Move.LIZARD],
    Move.PAPER: [Move.ROCK, Move.SPOCK],
    Move.SCISSORS: [Move.PAPER, Move.LIZARD],
    Move.LIZARD: [Move.PAPER, Move.SPOCK],
    Move.SPOCK: [Move.ROCK, Move.SCISSORS],
}
