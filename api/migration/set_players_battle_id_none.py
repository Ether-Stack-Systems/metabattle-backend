import logging

from api.database import db

logger = logging.getLogger(__name__)


def set_players_battle_id_none():
    players = db.players.get_many(current_battle_id={'$ne': None})

    logger.info(f'Setting battle_id to None for {len(players)} players...')

    for player in players:
        db.players.update_with(player, current_battle_id=None)
