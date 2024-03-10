import random

from api import db, rewards
from api.game.battle import create_battle, process_battle_round_by_id, process_battle_round
from api.game.model import Battle, Move, BattleResult, ALL_MOVES
from api.model import Player

PC_ID = 'pc'


def create_pve(player_id: str, max_score: int = 1, meta_bet: float | None = None) -> Battle:
    return create_battle(player_id, PC_ID, max_score, meta_bet)


def process_pve_round(battle_id: str, player_move: Move) -> Battle:
    pc_move = random.choice(list(Move))
    return process_battle_round_by_id(battle_id, player_move, pc_move)


def record_player_pve(battle: Battle, player: Player) -> Player:
    player.pve_count += 1
    player.current_battle_id = None
    if battle.winner_id == player.id:
        player.pve_won += 1
    db.players.update(player)
    return player


def process_pve_battle(battle: Battle, player: Player, player_move: Move) -> Battle:
    pc_move = random.choice(ALL_MOVES)
    battle = process_battle_round(battle, player_move, pc_move)

    if battle.result is not None:
        _ = record_player_pve(battle, player)
        meta_earned = None
        if battle.winner_id == player.id:
            meta_earned = rewards.pay_meta(player, battle).amount
        battle.result = BattleResult(
            winner_id=battle.winner_id,
            p1_score=battle.rounds[-1].p1_score,
            p2_score=battle.rounds[-1].p2_score,
            meta_earned=meta_earned
        )
        db.battles.update(battle)

    return battle


def process_pve_battle_by_id(battle_id: str, player: Player, player_move: Move) -> Battle:
    battle = db.battles.get_by_primary_key(battle_id)
    if battle.winner_id is not None:
        raise ValueError(f'Battle {battle_id} is already finished')

    return process_pve_battle(battle, player, player_move)
