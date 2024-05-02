from pymongo import MongoClient


def create_meta_database() -> 'MetaDatabase':
    from env import settings
    from api.database.meta_database import MetaDatabase

    mongodb_client = MongoClient(host=settings.mongodb_host, port=settings.mongodb_port)
    mongodb_database = mongodb_client[settings.db_name or settings.service_name]
    return MetaDatabase(mongodb_database)


db = create_meta_database()
