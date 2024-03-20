import logging
import random

from api import db, rewards
from api.blockchain.meta_token import amount_to_micros
from api.blockchain.model import MetaBet, MetaBetInfo
from api.game.model import Battle, PveBattle, BattleEnd, PveRound, BattleResult, PveEnd, \
    get_round_result, BattleRound, RoundResult, ALL_MOVES, Move, get_round_score
from api.model import Player
from api.rewards import calculate_meta_prize_amount

PC_ID = 'pc'

logger = logging.getLogger(__name__)


def create_pve_battle(player: Player, max_score: int = 1, meta_bet: MetaBet | None = None) -> PveBattle:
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


def update_pve_battle(pve_battle: PveBattle, pve_round: PveRound) -> PveBattle:
    pve_battle.rounds.append(pve_round)

    if pve_round.score == pve_battle.max_score:
        pve_battle.end = PveEnd(
            result=RoundResult.WIN,
            score=pve_round.score,
            pc_score=pve_round.pc_score,
            meta_earned=pve_battle.meta_prize_amount
        )
    elif pve_round.pc_score == pve_battle.max_score:
        pve_battle.end = PveEnd(
            result=RoundResult.LOSE,
            score=pve_round.score,
            pc_score=pve_round.pc_score,
            meta_earned=None
        )

    db.pve_battles.update(pve_battle)
    return pve_battle


def pay_pve_reward(pve_battle: PveBattle, player: Player) -> float:
    if not pve_battle.player_won():
        return 0

    meta_reward = rewards.pay_meta(player, pve_battle.id, pve_battle.meta_prize_amount, pve_battle.meta_bet_id)
    return meta_reward.amount


def record_player_pve(pve_battle: PveBattle, player: Player) -> Player:
    player.pve_count += 1
    player.day_battle_count = (player.day_battle_count or 0) + 1
    player.current_pve_battle = None
    player.current_battle_id = None

    if pve_battle.player_won():
        player.pve_won += 1
        pay_pve_reward(pve_battle, player)

    db.players.update(player)
    logger.debug(f'Player {player.id} updated after PVE: {player.to_info()}')
    return player


def process_pve_round(player: Player, move: Move) -> PveBattle:
    pve_battle = db.pve_battles.get_by_primary_key(player.current_pve_battle.id)
    pc_move = random.choice(ALL_MOVES)

    round_result = get_round_result(move, pc_move)
    score, pc_score = get_round_score(move, pc_move)
    if len(pve_battle.rounds) > 0:
        score += pve_battle.rounds[-1].score
        pc_score += pve_battle.rounds[-1].pc_score

    pve_round = PveRound(
        move=move,
        pc_move=pc_move,
        result=round_result,
        score=score,
        pc_score=pc_score
    )
    pve_battle = update_pve_battle(pve_battle, pve_round)

    if pve_battle.is_ended():
        player = record_player_pve(pve_battle, player)
    else:
        player.current_pve_battle = pve_battle.to_info()
        db.players.update(player)

    return pve_battle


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
