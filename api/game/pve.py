import random

from api.game.battle import create_battle, process_battle_round
from api.game.model import Battle, PC_ID, Move


def create_pve(player_id: str, max_score: int = 1) -> Battle:
    return create_battle(player_id, PC_ID, max_score)


def process_pve_round(battle_id: str, player_move: Move) -> Battle | None:
    pc_move = random.choice(list(Move))
    return process_battle_round(battle_id, player_move, pc_move)


