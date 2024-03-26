from datetime import datetime

from api.database import db
from api.database.model.players import Player
from api.process import auth
from core.blockchain import meta
from api.process.metapunks import get_wallet_metapunks
from env import settings


def get_from_token(auth_token: str) -> Player:
    payload = auth.decode_jwt_token(auth_token)
    player = db.players.get_by_primary_key(payload.player_id)
    # TODO: finish proper auth (e.g. add timeout)
    # if player.auth_token != auth_token:
    #     raise HTTPException(status_code=401, detail=f'Invalid token for player {player.id}')
    return player


def calculate_pve_delay_seconds(player: Player) -> int | None:
    if player.day_battle_count is None or player.day_battle_count < settings.pve_battles_limit:
        return None

    today_time = datetime.now().time()
    day_seconds = 24 * 60 * 60
    today_seconds = today_time.hour * 60 * 60 + today_time.minute * 60 + today_time.second
    return day_seconds - today_seconds


def update_player(player: Player) -> Player:
    if not player.meta_opted_in:
        player.meta_opted_in = meta.is_opted_in(player.id)

    metapunk_infos = get_wallet_metapunks(player.id)
    player.metapunk_ids = [metapunk_info.asa_id for metapunk_info in metapunk_infos]

    today_id = datetime.now().date().day
    if player.day_id != today_id:
        player.day_id = today_id
        player.day_battle_count = 0
    player.pve_delay_seconds = calculate_pve_delay_seconds(player)

    db.players.update(player)

    return player


def get_updated_by_id(player_id: str) -> Player:
    player = db.players.get_by_primary_key(player_id)
    return update_player(player)


def get_updated_from_token(auth_token: str) -> Player:
    player = get_from_token(auth_token)
    return update_player(player)
