from api.migration.battles_to_pve_battles import migrate_battles_to_pve_battles
from api.migration.calculate_players_meta_earned import migrate_players_to_having_meta_earned


# TODO: move to background
def migrate() -> None:
    migrate_battles_to_pve_battles()
    migrate_players_to_having_meta_earned()
