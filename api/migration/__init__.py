from api.migration.calculate_players_meta_earned import migrate_players_to_having_meta_earned
from api.migration.set_players_battle_id_none import set_players_battle_id_none


# TODO: move to background
def migrate() -> None:
    set_players_battle_id_none()
    migrate_players_to_having_meta_earned()
