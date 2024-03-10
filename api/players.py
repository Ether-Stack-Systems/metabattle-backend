from fastapi import HTTPException

from api import auth, db
from api.blockchain import meta_token
from api.model import Player


def get_from_token(auth_token: str) -> Player:
    payload = auth.decode_jwt_token(auth_token)
    player = db.players.get_by_primary_key(payload.player_id)
    if player.auth_token != auth_token:
        raise HTTPException(status_code=401, detail=f'Invalid token for player {player.id}')
    return player


def get_updated_from_token(auth_token: str) -> Player:
    player = get_from_token(auth_token)
    if not player.meta_opted_in:
        player.meta_opted_in = meta_token.is_opted_in(player.id)
        if player.meta_opted_in:
            db.players.update(player)

    return player
