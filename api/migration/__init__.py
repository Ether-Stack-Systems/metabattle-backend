from api.migration.battles_to_pve_battles import migrate_battles_to_pve_battles


def migrate() -> None:
    migrate_battles_to_pve_battles()
