from typing import TypeVar

from pymongo import MongoClient

from api.blockchain.model import MetaReward, MetaBet
from api.classes import DbManager
from api.game.model import Battle, PveBattle
from api.model import AuthVerification, Player, MetapunkBattle
from env import settings


EntityT = TypeVar('EntityT', bound='BaseEntity')

mongo_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)
all_collections: dict[str, DbManager[EntityT]] = {}


def new_collection(name: str, elem_type: type[EntityT]) -> DbManager[EntityT]:
    db_manager = DbManager(name, elem_type, mongo_client[settings.service_name][name])
    all_collections[name] = db_manager
    return db_manager


def get_collection(name: str) -> DbManager[EntityT] | None:
    return all_collections.get(name)


auth_verifications = new_collection('auth_verifications', AuthVerification)
players = new_collection('players', Player)
battles = new_collection('battles', Battle)
pve_battles = new_collection('pve_battles', PveBattle)
meta_rewards = new_collection('meta_rewards', MetaReward)
meta_bets = new_collection('meta_bets', MetaBet)
metapunk_battles = new_collection('metapunk_battles', MetapunkBattle)
