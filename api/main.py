import logging
import traceback
from functools import wraps

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

from api import auth, db, players, rewards
from api.blockchain import treasury_address
from api.blockchain.meta_token import META_ASA_ID
from api.blockchain.model import MetaReward, MetaBet
from api.game.model import Move, PveBattleInfo, Battle, BattleMetaBet
from api.game.pve import create_pve_battle, battle_to_pve_battle, process_pve_round
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.migration import migrate
from api.model import PlayerInfo
from api.util import entity_id_to_metabattle_id
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.6.3',
    debug=True
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

LOG_FORMAT = '[%(asctime)s][%(levelname)s][%(name)s] %(message)s'
LOG_DATE_FORMAT = '%I:%M:%S'
logging.basicConfig(
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
    level=settings.log_level
)

logging.getLogger('connectionpool').setLevel(logging.INFO)
logger = logging.getLogger(__name__)


def wrap_exceptions(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except HTTPException:
            raise
        except Exception as e:
            full_traceback = traceback.format_exc()
            logger.error(full_traceback)
            raise HTTPException(status_code=420, detail=f'Internal Error: {e}')
    return wrapper


# AUTH API

class AuthVerificationCode(BaseModel):
    algo_address: str
    verification_code: str


@app.post('/auth/verify', tags=['Auth'])
@wrap_exceptions
async def request_auth_verification(algo_address: str) -> AuthVerificationCode:
    logger.debug(f'Verifying {algo_address}...')

    verification = auth.get_verification(algo_address)
    return AuthVerificationCode(
        verification_code=verification.verification_code,
        algo_address=verification.algo_address
    )


class AuthToken(BaseModel):
    access_token: str
    token_type: str


@app.post('/auth/token', tags=['Auth'])
@wrap_exceptions
async def obtain_auth_token(
        algo_address: str,
        verification_txid: str
) -> AuthToken:
    logger.debug(f'Getting token for {algo_address}, txid: {verification_txid}...')

    auth_token = auth.get_auth_token(algo_address, verification_txid)
    return AuthToken(
        access_token=auth_token,
        token_type='bearer'
    )


# PVE API

@app.post('/pve/start', tags=['PVE'])
@wrap_exceptions
async def start_new_pve_battle(
        auth_token: str
) -> PveBattleInfo:
    player = players.get_updated_from_token(auth_token)
    if player.pve_delay_seconds is not None:
        raise HTTPException(status_code=420, detail=f'PVE is not available for {player.pve_delay_seconds} seconds!')
    logger.debug(f'New PVE battle for {player.id}!')

    pve_battle = create_pve_battle(player=player, max_score=settings.pve_max_score)
    logger.debug(f'New PVE battle created: {pve_battle.to_dict()}')

    return pve_battle.to_info()


@app.post('/pve/round', tags=['PVE'])
@wrap_exceptions
async def process_pve_battle_round(
        auth_token: str,
        battle_id: str,  # TODO: remove after migration
        move: Move
) -> PveBattleInfo:
    player = players.get_updated_from_token(auth_token)
    if player.current_pve_battle is None:
        raise HTTPException(status_code=420, detail=f'No active PVE battle for {player.id}!')
    logger.debug(f'PVE round for user {player.id}, battle {player.current_pve_battle.id}, player_move = {move}.')

    pve_battle = process_pve_round(player, move)
    return pve_battle.to_info()


class PlayerStats(BaseModel):
    id: str
    name: str | None = None
    pve_count: int
    pve_won: int


@app.get('/pve/leaderboard', tags=['PVE'])
@wrap_exceptions
async def get_pve_leaderboard(password: str) -> list[PlayerStats]:
    check_admin_password(password)
    all_players = db.players.get_all()
    player_infos = []
    for player in all_players:
        player_infos.append(PlayerStats(
            id=player.id,
            name=player.name,
            pve_count=player.pve_count,
            pve_won=player.pve_won
        ))
    player_infos = sorted(player_infos, key=lambda p: p.pve_won, reverse=True)
    return player_infos


# REWARDS API

class TxInfo(BaseModel):
    amount_micros: int
    asa_id: int
    receiver_address: str
    note: str


class MetaBetInfo(BaseModel):
    pay_tx: TxInfo


@app.post('/bet/meta', tags=['Rewards'])
@wrap_exceptions
async def place_meta_bet(
        auth_token: str,
        amount: float
) -> MetaBetInfo:
    player = players.get_from_token(auth_token)
    logger.debug(f'New PVE bet for {player.id}, amount = {amount}.')
    meta_bet = rewards.create_bet(player, amount)
    return MetaBetInfo(
        pay_tx=TxInfo(
            amount_micros=meta_bet.amount_micros,
            asa_id=META_ASA_ID,
            receiver_address=treasury_address,
            note=f'{entity_id_to_metabattle_id('bet', meta_bet.id)}'
        )
    )


@app.post('/pve/bet/place', tags=['Rewards'])
@wrap_exceptions
async def pve_place_meta_bet(
        auth_token: str,
        battle_id: str,
        amount: float
) -> MetaBetInfo:
    player = players.get_from_token(auth_token)
    logger.debug(f'New PVE META bet for {player.id}, battle_id = {battle_id}, amount = {amount}.')

    battle = db.battles.get_by_primary_key(battle_id)
    if battle.has_started():
        raise HTTPException(status_code=420, detail=f'Battle {battle_id} has already started!')

    meta_bet = rewards.create_bet(player, amount, battle_id)
    return MetaBetInfo(
        pay_tx=TxInfo(
            amount_micros=meta_bet.amount_micros,
            asa_id=META_ASA_ID,
            receiver_address=treasury_address,
            note=f'{entity_id_to_metabattle_id('bet', meta_bet.id)}'
        )
    )


def get_pve_bet_info(meta_bet: MetaBet | None) -> BattleMetaBet | None:
    if meta_bet is None:
        return None
    return BattleMetaBet(
        amount=meta_bet.amount,
        p1_bet_id=meta_bet.id,
        p2_bet_id=None
    )


def update_pve(battle: Battle, meta_bet: MetaBet | None) -> Battle:
    if meta_bet is not None:
        if meta_bet.battle_id is None:
            meta_bet.battle_id = battle.id
            db.meta_bets.update(meta_bet)
        battle.meta_bet = get_pve_bet_info(meta_bet)
        db.battles.update(battle)
    return battle


@app.post('/pve/bet/confirm', tags=['Rewards'])
@wrap_exceptions
async def confirm_meta_bet(
        auth_token: str,
        battle_id: str,
        amount: float,
        pay_txid: str
) -> PveBattleInfo:
    player = players.get_from_token(auth_token)
    logger.debug(f'New PVE META bet for {player.id}, battle_id = {battle_id}, amount = {amount}.')

    battle = db.battles.get_by_primary_key(battle_id)
    if battle.has_started():
        raise HTTPException(status_code=420, detail=f'Battle {battle_id} has already started!')

    meta_bet = rewards.verify_bet(player, amount, pay_txid)
    battle = update_pve(battle, meta_bet)

    return battle_to_pve_battle(battle, player).to_info()


# PLAYER API

@app.get('/player/', tags=['Player'])
@wrap_exceptions
async def get_player_by_auth_token(auth_token: str) -> PlayerInfo:
    player = players.get_updated_from_token(auth_token)
    return player.to_info()


@app.get('/player/current-pve', tags=['Deprecated'])
@wrap_exceptions
async def get_player_current_battle(auth_token: str) -> PveBattleInfo | None:
    player = players.get_updated_from_token(auth_token)
    return player.current_pve_battle


@app.get('/player/metapunks', tags=['Deprecated'])
@wrap_exceptions
async def get_player_metapunks(player_id: str) -> list[MetapunkInfo]:
    return get_wallet_metapunks(player_id)


# ADMIN API

def check_admin_password(password: str) -> None:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail='Wrong admin password!')


@app.get('/players', tags=['Admin'])
@wrap_exceptions
async def get_all_players(password: str) -> list[PlayerInfo]:
    check_admin_password(password)
    return [p.to_info() for p in db.players.get_all()]


# TODO: check
@app.post('/rewards/resend', tags=['Admin'])
@wrap_exceptions
async def resend_player_failed_rewards(password: str, player_id: str) -> list[MetaReward]:
    check_admin_password(password)
    player = db.players.get_by_primary_key(player_id)
    player_rewards = db.meta_rewards.get_many(player_id=player_id, sent=False)
    successful_rewards = []
    for reward in player_rewards:
        sent_reward = rewards.pay_reward(player, reward)
        successful_rewards.append(sent_reward)

    return successful_rewards


# DB API

class DbGetParams(BaseModel):
    collection_name: str
    query: dict = {}
    show_last_cnt: int | None = None
    reverse: bool = False


@app.post('/db/get_many', tags=['DB'])
@wrap_exceptions
async def get_any_entities_by_dict_query(
        password: str,
        params: DbGetParams
) -> list[dict]:
    check_admin_password(password)
    collection = db.get_collection(params.collection_name)
    if collection is None:
        raise HTTPException(status_code=404, detail=f'No such collection: {params.collection_name}!')
    entities = collection.get_many(**params.query)
    entity_dicts = [e.to_dict() for e in entities]
    if params.reverse:
        entity_dicts = reversed(entity_dicts)
    if params.show_last_cnt is not None and len(entity_dicts) > params.show_last_cnt:
        entity_dicts = entity_dicts[-params.show_last_cnt:]
    return entity_dicts


class DbCountParams(BaseModel):
    collection_name: str
    query: dict = {}


@app.post('/db/count', tags=['DB'])
@wrap_exceptions
async def get_entity_count(
        password: str,
        params: DbCountParams
) -> dict:
    check_admin_password(password)
    collection = db.get_collection(params.collection_name)
    if collection is None:
        raise HTTPException(status_code=404, detail=f'No such collection: {params.collection_name}!')

    return {
        'count': collection.count(**params.query)
    }


if __name__ == '__main__':
    if settings.migrate:
        migrate()

    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
