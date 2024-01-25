from typing import Any

from pymongo import MongoClient

from api.db.db_manager import DbManager
from api.db.model import AuthVerification, Player
from env import settings

mongo_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)


def new_collection(name: str, elem_type: Any) -> DbManager:
    return DbManager(name, elem_type, mongo_client[settings.service_name][name])


auth_verifications = new_collection('auth_verifications', AuthVerification)
players = new_collection('players', Player)
