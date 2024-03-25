import logging

from api import db
from api.blockchain import treasury_address, meta_token
from api.blockchain.meta_token import amount_to_micros
from api.blockchain.model import MetaReward, MetaBet
from api.model import Player
from api.util import entity_id_from_metabattle_id
from env import settings

logger = logging.getLogger(__name__)


def pay_meta_reward(player: Player, meta_reward: MetaReward) -> MetaReward:
    if not player.meta_opted_in:
        logger.error(f'Not opted in for META, cannot pay META to {player.id}')
        return meta_reward

    try:
        meta_reward.txid = meta_token.send(player.id, meta_reward.amount, note=f'GODLIKE DANCE, {player.show_name}!')
        if meta_reward.txid is not None:
            db.meta_rewards.update(meta_reward)
    except Exception as e:
        logger.error(f'Failed to send META reward, but it saved in DB. Error: {e}', exc_info=True)

    return meta_reward


def pay_meta(player: Player, battle_id: str, amount: float, bet_id: str | None = None) -> MetaReward:
    # TODO: check bet_id is not paid yet
    reward = MetaReward(
        player_id=player.id,
        battle_id=battle_id,
        amount=amount,
        bet_id=bet_id
    )
    db.meta_rewards.create(reward)

    return pay_meta_reward(player, reward)


def create_bet(player: Player, amount: float, battle_id: str | None = None) -> MetaBet:
    logger.debug(f'Creating bet for {player.id} with {amount} META')
    meta_bet = MetaBet(
        player_id=player.id,
        amount=amount,
        amount_micros=amount_to_micros(amount),
        battle_id=battle_id
    )
    db.meta_bets.create(meta_bet)
    return meta_bet


def verify_bet(player: Player, amount: float, txid: str) -> MetaBet:
    logger.debug(f'Verifying bet for {player.id} with {amount} META')
    # TODO: check txid is not recorded yet
    transfer = meta_token.verify_transfer(
        sender=player.id,
        receiver=treasury_address,
        txid=txid,
        amount=amount
    )
    meta_bet_id = entity_id_from_metabattle_id(transfer.note)
    meta_bet = db.meta_bets.get_by_primary_key(meta_bet_id)
    meta_bet.pay_txid = txid
    db.meta_bets.update(meta_bet)
    return meta_bet


def calculate_meta_prize_amount(player: Player, meta_bet: MetaBet | None = None) -> float:
    if meta_bet is not None:
        # TODO: take fees here
        return meta_bet.amount * 2
    metapunks_multiplier = 3 if len(player.metapunk_ids) > 0 else 1
    return settings.pve_meta_reward_amount * metapunks_multiplier
