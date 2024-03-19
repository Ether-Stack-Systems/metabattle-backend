import logging

from api import db
from api.game.pve import battle_to_pve_battle

logger = logging.getLogger(__name__)


def migrate_battles_to_pve_battles():
    pve_battles_count = db.pve_battles.count()
    if pve_battles_count > 0:
        logger.info('pve_battles collection is not empty. Skipping migration...')
        return

    logger.info('Migrating battles to pve_battles...')

    battles = db.battles.get_all()
    pve_battles = db.pve_battles.get_all()
    pve_battle_ids = [pve_battle.id for pve_battle in pve_battles]
    battles_to_migrate = [battle for battle in battles if battle.id not in pve_battle_ids]
    logger.info(f'In total {len(battles)}, {len(battles_to_migrate)} battles to migrate.')

    all_players = db.players.get_all()
    player_by_id = {player.id: player for player in all_players}

    migrated_cnt = 0
    errors_cnt = 0
    for battle in battles_to_migrate:
        try:
            player = player_by_id[battle.p1_id]
            pve_battle = battle_to_pve_battle(battle, player)
            db.pve_battles.create(pve_battle)
            migrated_cnt += 1
        except Exception as e:
            errors_cnt += 1
            logger.error(f'Failed to migrate battle {battle.id}. Error: {e}', exc_info=True)

    logger.info(f'Migrated {migrated_cnt} battles, {errors_cnt} errors.')
