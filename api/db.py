from pymongo import MongoClient

from api.classes import DbManager
from api.game.model import Battle
from api.model import AuthVerification, Player, MetaReward, MetaBet, MetapunkBattle
from env import settings

mongo_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)


def new_collection[T](name: str, elem_type: type[T]) -> DbManager[T]:
    return DbManager(name, elem_type, mongo_client[settings.service_name][name])


auth_verifications = new_collection('auth_verifications', AuthVerification)
players = new_collection('players', Player)
battles = new_collection('battles', Battle)
meta_rewards = new_collection('meta_rewards', MetaReward)
meta_bets = new_collection('meta_bets', MetaBet)
metapunk_battles = new_collection('metapunk_battles', MetapunkBattle)
