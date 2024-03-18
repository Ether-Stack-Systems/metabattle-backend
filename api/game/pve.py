import logging
import random
from datetime import datetime, timedelta

from api import db, rewards
from api.game.battle import create_battle, process_battle_round_by_id, process_battle_round
from api.game.model import Battle, Move, BattleResult, ALL_MOVES, BattleMetaBet
from api.model import Player, MetaBet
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


def create_pve(player: Player, max_score: int = 1, meta_bet: MetaBet | None = None) -> Battle:
    battle = create_battle(
        p1_id=player.id,
        p2_id=PC_ID,
        max_score=max_score,
        meta_bet=get_pve_bet_info(meta_bet)
    )
    player.current_battle_id = battle.id
    db.players.update(player)
    if meta_bet is not None:
        meta_bet.battle_id = battle.id
        db.meta_bets.update(meta_bet)
    return battle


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


def is_able_to_pve_nft(player: Player) -> bool:
    if len(player.metapunk_ids) == 0:
        return True

    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period

    for metapunk_id in player.metapunk_ids:
        nft_battle_count = db.metapunk_battles.count(
            metapunk_id=metapunk_id,
            created={'$gt': from_time, '$lt': to_time}
        )
        if nft_battle_count >= settings.pve_battles_limit:
            return False

    return True


def calculate_pve_delay_nft(player: Player) -> timedelta | None:
    if len(player.metapunk_ids) == 0:
        return None

    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    delay = None

    for metapunk_id in player.metapunk_ids:
        nft_battles = db.metapunk_battles.get_many(
            metapunk_id=metapunk_id,
            created={'$gt': from_time, '$lt': to_time}
        )
        if len(nft_battles) < settings.pve_battles_limit:
            continue

        the_battle = nft_battles[-settings.pve_battles_limit]
        battle_delay = to_time - the_battle.created
        if delay is None or battle_delay > delay:
            delay = battle_delay

    return delay


def is_able_to_pve(player: Player) -> bool:
    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    player_battle_count = db.battles.count(
        p1_id=player.id,
        created={'$gt': from_time, '$lt': to_time}
    )
    logger.debug(f'Player {player.id} has {player_battle_count} battles in the last {settings.pve_limit_period}.')
    return player_battle_count < settings.pve_battles_limit


def calculate_pve_delay(player: Player) -> timedelta | None:
    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    player_battles = db.battles.get_many(
        p1_id=player.id,
        created={'$gt': from_time, '$lt': to_time}
    )
    if len(player_battles) < settings.pve_battles_limit:
        return None

    the_battle = player_battles[-settings.pve_battles_limit]
    return to_time - the_battle.created


def calculate_pve_delay_seconds(player: Player) -> int | None:
    if player.day_battle_count is None or player.day_battle_count < settings.pve_battles_limit:
        return None

    today_time = datetime.now().time()
    day_seconds = 24 * 60 * 60
    today_seconds = today_time.hour * 60 * 60 + today_time.minute * 60 + today_time.second
    return day_seconds - today_seconds
