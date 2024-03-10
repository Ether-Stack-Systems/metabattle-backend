import logging

from api import db
from api.blockchain import treasury_address, meta_token
from api.game.model import Battle
from api.metapunks import get_wallet_metapunks
from api.model import Player, MetaReward, MetaBet
from env import settings

logger = logging.getLogger(__name__)


def pay_meta(player: Player, battle: Battle) -> MetaReward:
    if battle.meta_bet is None:
        meta_amount = settings.pve_meta_reward_amount

        # TODO: refactor, cache holder or not
        player_metapunks = get_wallet_metapunks(player.id)
        if len(player_metapunks) > 0:
            meta_amount = meta_amount * 3
    else:
        # TODO: take fee
        meta_amount = battle.meta_bet * 2

    reward = MetaReward(
        player_id=player.id,
        battle_id=battle.id,
        amount=meta_amount
    )
    db.meta_rewards.create(reward)

    try:
        reward.txid = meta_token.send(player.id, reward.amount, note=f'Good battle, {player.name}!')
        if reward.txid is not None:
            db.meta_rewards.update(reward)
    except Exception as e:
        logger.error(f'Failed to send META reward, but it saved in DB. Error: {e}', exc_info=True)

    return reward


def save_bet(player: Player, amount: float, txid: str) -> MetaBet:
    # TODO: check txid is not recorded yet
    meta_token.verify_transfer(
        sender=player.id,
        receiver=treasury_address,
        txid=txid,
        amount=amount
    )
    meta_bet = MetaBet(
        player_id=player.id,
        amount=amount,
        txid=txid
    )
    db.meta_bets.create(meta_bet)
    return meta_bet
