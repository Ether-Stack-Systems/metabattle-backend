from typing import Type

from pymongo.database import Database

from api.classes import DbManager


# HOW TO IMPLEMENT THIS CLASS? Example!
#
# class MetaDatabase(AbstractDatabase):
#     def __init__(self, mongodb_database: Database):
#         super().__init__(mongodb_database)
#         self.players = self.create_db_manager_for_type(Player)
#
class EntitiesDatabase:
    def __init__(self, mongodb_database: Database):
        self.mongodb_database = mongodb_database
        self.db_manager_by_name = {}

    def get_collection_by_name(self, name: str) -> DbManager | None:
        return self.db_manager_by_name.get(name)

    def create_db_manager_for_type[EntityT](self, elem_type: Type[EntityT]) -> DbManager[EntityT]:
        db_manager = DbManager.create_for_type(elem_type, self.mongodb_database)
        self.db_manager_by_name[db_manager.name] = db_manager
        return db_manager
