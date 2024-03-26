from typing import TypeVar

from pymongo import MongoClient

from api.blockchain.model import MetaReward, MetaBet
from api.classes import DbManager
from api.game.model import Battle, PveBattle
from api.model import AuthVerification, Player, MetapunkBattle
from env import settings


EntityT = TypeVar('EntityT', bound='BaseEntity')

mongodb_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)
mongodb_database = mongodb_client[settings.db_name]
all_collections: dict[str, DbManager[EntityT]] = {}


def create_db_manager(elem_type: type[EntityT]) -> DbManager[EntityT]:
    db_manager = DbManager.create_for_type(elem_type, mongodb_database)
    all_collections[db_manager.name] = db_manager
    return db_manager


def get_collection(name: str) -> DbManager[EntityT] | None:
    return all_collections.get(name)


auth_verifications = create_db_manager(AuthVerification)
players = create_db_manager(Player)
battles = create_db_manager(Battle)
pve_battles = create_db_manager(PveBattle)
meta_rewards = create_db_manager(MetaReward)
meta_bets = create_db_manager(MetaBet)
metapunk_battles = create_db_manager(MetapunkBattle)
