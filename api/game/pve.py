import random

from api.game.battle import create_battle, process_battle_round
from api.game.model import Battle, Move

PC_ID = 'pc'


def create_pve(player_id: str, max_score: int = 1, meta_bet: float | None = None) -> Battle:
    return create_battle(player_id, PC_ID, max_score, meta_bet)


def process_pve_round(battle_id: str, player_move: Move) -> Battle:
    pc_move = random.choice(list(Move))
    return process_battle_round(battle_id, player_move, pc_move)
