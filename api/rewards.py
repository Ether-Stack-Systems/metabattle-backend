import logging

from api import db
from api.blockchain.meta_token import send_meta_token
from api.model import Player, MetaReward
from env import settings


logger = logging.getLogger(__name__)


def pay_meta(player: Player, battle_id: str) -> MetaReward:
    reward = MetaReward(
        player_id=player.id,
        battle_id=battle_id,
        amount=settings.pve_meta_reward_amount
    )
    db.meta_rewards.create(reward)

    try:
        reward.txid = send_meta_token(player.id, reward.amount, note=f'Good battle, {player.name}!')
        if reward.txid is not None:
            db.meta_rewards.update(reward)
    except Exception as e:
        logger.error(f'Failed to send META reward, but it saved in DB. Error: {e}', exc_info=True)

    return reward
