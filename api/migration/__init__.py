from api.migration.battles_to_pve_battles import migrate_battles_to_pve_battles
from env import settings


def migrate() -> None:
    if settings.migrate:
        migrate_battles_to_pve_battles()
