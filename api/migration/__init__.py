from api.migration.calculate_players_meta_earned import migrate_players_to_having_meta_earned
from api.migration.metapunk_ids_to_info import metapunk_ids_to_null
from api.migration.set_player_battle_stats import set_battles_stats
from api.migration.set_players_battle_id_none import set_players_battle_id_none


def migrate() -> None:
    set_battles_stats()
