from pymongo.database import Database as MongoDatabase

from core.classes import EntitiesDatabase


class MetaDatabase(EntitiesDatabase):
    def __init__(self, mongodb_database: MongoDatabase):
        from api.database.model.pve_battles import PveBattle
        from api.database.model.auth import AuthVerification
        from api.database.model.players import Player
        from api.database.model.rewards import MetaReward
        from api.database.model.rewards import MetaBet

        super().__init__(mongodb_database)

        self.players = self.create_collection_manager_for_type(Player)
        self.auth_verifications = self.create_collection_manager_for_type(AuthVerification)
        self.pve_battles = self.create_collection_manager_for_type(PveBattle)
        self.meta_rewards = self.create_collection_manager_for_type(MetaReward)
        self.meta_bets = self.create_collection_manager_for_type(MetaBet)
