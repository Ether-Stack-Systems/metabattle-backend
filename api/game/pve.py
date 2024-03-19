import logging
import random

from api import db, rewards
from api.blockchain.meta_token import amount_to_micros
from api.blockchain.model import MetaBet, MetaBetInfo
from api.game.battle import process_battle_round_by_id, process_battle_round
from api.game.model import Battle, Move, ALL_MOVES, BattleMetaBet, PveBattle, BattleEnd, PveRound, BattleResult, PveEnd, \
    get_round_result, BattleRound
from api.model import Player
from api.rewards import calculate_meta_prize_amount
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


def battle_to_pve_battle(battle: Battle, player: Player) -> PveBattle:
    meta_bet = None if battle.meta_bet is None else MetaBetInfo(
        amount=battle.meta_bet.amount,
        amount_micros=amount_to_micros(battle.meta_bet.amount),
        id=battle.meta_bet.p1_bet_id,
    )
    pve_battle = PveBattle(
        id=battle.id,
        created=battle.created,
        player_id=player.id,
        max_score=battle.max_score,
        meta_prize_amount=calculate_meta_prize_amount(player, battle.meta_bet),
        meta_bet=meta_bet,
        rounds=[battle_round_to_pve_round(r) for r in battle.rounds],
        end=battle_end_to_pve_end(battle.result)
    )
    return pve_battle
