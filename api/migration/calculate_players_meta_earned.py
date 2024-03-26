import logging

from api.database import db

logger = logging.getLogger(__name__)


def migrate_players_to_having_meta_earned():
    players = db.players.get_all()

    logger.info(f'Migrating {len(players)} players to have meta earned...')

    for player in players:
        if player.meta_earned > 0:
            continue

        meta_rewards = db.meta_rewards.get_many(player_id=player.id)
        total_amount = 0
        for meta_reward in meta_rewards:
            total_amount += meta_reward.amount
        player.meta_earned = total_amount
        db.players.update(player)
