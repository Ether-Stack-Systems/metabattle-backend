import logging
import random

from api import db, rewards
from api.blockchain.model import MetaBet
from api.game.battle import process_battle_round_by_id, process_battle_round
from api.game.model import Battle, Move, ALL_MOVES, BattleMetaBet, PveBattle, BattleEnd
from api.model import Player
from env import settings

PC_ID = 'pc'

logger = logging.getLogger(__name__)


def get_pve_bet_info(meta_bet: MetaBet | None) -> BattleMetaBet | None:
    if meta_bet is None:
        return None
    return BattleMetaBet(
        amount=meta_bet.amount,
        p1_bet_id=meta_bet.id,
        p2_bet_id=None
    )


def calculate_meta_prize_amount(player: Player, meta_bet: MetaBet | None = None) -> float:
    if meta_bet is not None:
        # TODO: take fees here
        return meta_bet.amount * 2
    metapunks_multiplier = 3 if len(player.metapunk_ids) > 0 else 1
    return settings.pve_meta_reward_amount * metapunks_multiplier


def create_pve(player: Player, max_score: int = 1, meta_bet: MetaBet | None = None) -> PveBattle:
    pve = PveBattle(
        player_id=player.id,
        max_score=max_score,
        meta_prize_amount=calculate_meta_prize_amount(player, meta_bet),
        meta_bet=meta_bet.to_info() if meta_bet is not None else None
    )
    db.pve_battles.create(pve)
    # TODO: remove after migration to current_pve_battle
    player.current_battle_id = pve.id
    player.current_pve_battle = pve.to_info()
    db.players.update(player)
    if meta_bet is not None:
        meta_bet.battle_id = pve.id
        db.meta_bets.update(meta_bet)
    return pve


def update_pve(battle: Battle, meta_bet: MetaBet | None) -> Battle:
    if meta_bet is not None:
        if meta_bet.battle_id is None:
            meta_bet.battle_id = battle.id
            db.meta_bets.update(meta_bet)
        battle.meta_bet = get_pve_bet_info(meta_bet)
        db.battles.update(battle)
    return battle


def process_pve_round(battle_id: str, player_move: Move) -> Battle:
    pc_move = random.choice(list(Move))
    return process_battle_round_by_id(battle_id, player_move, pc_move)


def record_player_pve(battle: Battle, player: Player) -> Player:
    player.pve_count += 1
    player.day_battle_count = (player.day_battle_count or 0) + 1
    player.current_battle_id = None
    if battle.winner_id == player.id:
        player.pve_won += 1
    db.players.update(player)
    return player


def pay_reward(battle: Battle, player: Player) -> float | None:
    if battle.winner_id != player.id:
        return None

    if battle.meta_bet is not None:
        # TODO: add fee
        amount = battle.meta_bet.amount * 2
        bet_id = battle.meta_bet.p1_bet_id
        meta_reward = rewards.pay_meta(player, battle.id, amount, bet_id)
        return meta_reward.amount

    meta_amount = settings.pve_meta_reward_amount
    if len(player.metapunk_ids) > 0:
        meta_amount = meta_amount * 3
    meta_reward = rewards.pay_meta(player, battle.id, meta_amount)
    return meta_reward.amount


def process_pve_battle(battle: Battle, player: Player, player_move: Move) -> Battle:
    pc_move = random.choice(ALL_MOVES)
    battle = process_battle_round(battle, player_move, pc_move)
    if battle.result is None:
        return battle

    player = record_player_pve(battle, player)
    meta_earned = pay_reward(battle, player)
    battle.result = BattleEnd(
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
