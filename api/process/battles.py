import random

from api.database.model.battles import ALL_MOVES, Move, RoundResult, WIN_RULES


def choose_random_move() -> Move:
    return random.choice(ALL_MOVES)


def get_round_result(player_move: Move, opponent_move: Move) -> RoundResult:
    if player_move == opponent_move:
        return RoundResult.DRAW
    if opponent_move in WIN_RULES[player_move]:
        return RoundResult.WIN
    return RoundResult.LOSE


def get_round_score(player_move: Move, opponent_move: Move) -> tuple[int, int]:
    player_result = get_round_result(player_move, opponent_move)
    opponent_result = get_round_result(opponent_move, player_move)
    return player_result.earned_points, opponent_result.earned_points


def get_winner_id(p1_id: str, p1_move: Move, p2_id: str, p2_move: Move) -> str | None:
    if p1_move == p2_move:
        return None
    if p2_move in WIN_RULES[p1_move]:
        return p1_id
    return p2_id
