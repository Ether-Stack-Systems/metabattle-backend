import logging

from api.database import db
from api.database.model.battles import RoundResult, Move
from api.database.model.players import Player, MetaRewardInfo
from api.database.model.pve_battles import PveBattle, PveRound, PveEnd
from api.database.model.rewards import MetaBet, MetaReward
from api.process import rewards
from api.process.battles import choose_random_move, get_round_result, get_round_score
from api.process.rewards import calculate_meta_prize_amount


logger = logging.getLogger(__name__)


def create_pve_battle(player: Player, max_score: int = 1, meta_bet: MetaBet | None = None) -> PveBattle:
    pve_battle = PveBattle(
        player_id=player.id,
        max_score=max_score,
        meta_prize_amount=calculate_meta_prize_amount(player, meta_bet),
        meta_bet_info=meta_bet.to_info() if meta_bet is not None else None
    )
    db.pve_battles.create(pve_battle)
    player.current_pve_battle = pve_battle.to_info()
    db.players.update(player)
    if meta_bet is not None:
        meta_bet.battle_id = pve_battle.id
        db.meta_bets.update(meta_bet)
    return pve_battle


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


def reward_to_info(reward: MetaReward) -> MetaRewardInfo:
    return MetaRewardInfo(
        id=reward.id,
        amount=reward.amount,
        created=reward.created
    )


def update_battle_stats(player: Player, pve_battle: PveBattle) -> Player:
    if pve_battle.meta_bet_info is None:
        player.pve_stats.battles += 1
        if pve_battle.player_won():
            player.pve_stats.won += 1
            if pve_battle.end.meta_earned is not None:
                player.pve_stats.meta_earned += pve_battle.end.meta_earned
    else:
        player.pve_bet_stats.battles += 1
        if pve_battle.player_won():
            player.pve_bet_stats.won += 1
            player.pve_bet_stats.meta_earned += pve_battle.meta_prize_amount - pve_battle.meta_bet_info.amount
        else:
            player.pve_bet_stats.meta_earned -= pve_battle.meta_bet_info.amount

    return player


def record_player_pve(pve_battle: PveBattle, player: Player) -> Player:
    player.day_battle_count = (player.day_battle_count or 0) + 1
    player.current_pve_battle = None
    player = update_battle_stats(player, pve_battle)

    if pve_battle.player_won():
        meta_reward = rewards.pay_meta(player, pve_battle.id, pve_battle.meta_prize_amount, pve_battle.meta_bet_id)
        if meta_reward.txid is None:
            player.pending_rewards.append(reward_to_info(meta_reward))

    db.players.update(player)
    logger.debug(f'Player {player.id} updated after PVE: {player.to_info()}')
    return player


def process_pve_timeout(pve_battle: PveBattle, player: Player) -> Player:
    battle_info = pve_battle.to_info()
    pve_battle.end = PveEnd(
        result=RoundResult.TIMEOUT,
        score=battle_info.score,
        pc_score=battle_info.pc_score,
        meta_earned=None
    )
    db.pve_battles.update(pve_battle)
    player = record_player_pve(pve_battle, player)
    return player


def process_pve_round(pve_battle: PveBattle, player: Player, move: Move) -> PveBattle:
    pc_move = choose_random_move()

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
