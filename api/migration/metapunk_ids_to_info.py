from api.database import db


def metapunk_ids_to_null():
    db.players.update_many_with({}, metapunk_ids=None)
