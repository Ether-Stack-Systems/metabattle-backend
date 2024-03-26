from api.migration.calculate_players_meta_earned import migrate_players_to_having_meta_earned


# TODO: move to background
def migrate() -> None:
    migrate_players_to_having_meta_earned()
