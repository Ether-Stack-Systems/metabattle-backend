from pymongo import MongoClient
from pymongo.database import Database

from api.blockchain.model import MetaReward, MetaBet
from api.classes.database import EntitiesDatabase
from api.game.model import Battle, PveBattle
from api.model import AuthVerification, Player
from env import settings


mongodb_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)
mongodb_database = mongodb_client[settings.db_name]


class MetaDatabase(EntitiesDatabase):
    def __init__(self, mongodb_database: Database):
        super().__init__(mongodb_database)
        self.players = self.create_collection_manager_for_type(Player)
        self.auth_verifications = self.create_collection_manager_for_type(AuthVerification)
        self.battles = self.create_collection_manager_for_type(Battle)
        self.pve_battles = self.create_collection_manager_for_type(PveBattle)
        self.meta_rewards = self.create_collection_manager_for_type(MetaReward)
        self.meta_bets = self.create_collection_manager_for_type(MetaBet)

db = MetaDatabase(mongodb_database)
