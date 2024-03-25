import logging
import traceback
from datetime import datetime
from functools import wraps
from typing import TypeVar

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

from api import auth, db, players, rewards
from api.blockchain import TREASURY_ADDRESS
from api.blockchain.meta_token import META_ASA_ID
from api.blockchain.model import MetaReward
from api.classes import MetaError
from api.classes.meta_exception import MetaExceptions
from api.game.model import Move, PveBattleInfo
from api.game.pve import create_pve_battle, process_pve_round
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.migration import migrate
from api.model import PlayerInfo
from api.util import entity_id_to_metabattle_id
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.7.0',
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

start_time = datetime.now()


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


ResultT = TypeVar('ResultT')


class MetaResponse[ResultT](BaseModel):
    result: ResultT | None = None
    error: MetaError | None = None


def response[T](result: T | None = None, error: MetaError | None = None) -> MetaResponse[T]:
    return MetaResponse[T](result=result, error=error)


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
    pve_battle = db.pve_battles.get_by_primary_key(player.current_pve_battle.id)
    if pve_battle.meta_bet is not None and pve_battle.meta_bet.pay_txid is None:
        raise HTTPException(status_code=420, detail=f'PVE bet is not verified yet!')

    logger.debug(f'PVE round for user {player.id}, battle {player.current_pve_battle.id}, player_move = {move}.')

    pve_battle = process_pve_round(pve_battle, player, move)
    return pve_battle.to_info()


class TxData(BaseModel):
    amount_micros: int
    asa_id: int
    receiver_address: str
    note: str


class PveBetInfo(BaseModel):
    battle_id: str
    pay_tx: TxData


@app.post('/pve/bet/create', tags=['PVE'])
@wrap_exceptions
async def place_pve_bet_and_create_battle(
        auth_token: str,
        amount: float
) -> MetaResponse[PveBetInfo]:
    try:
        player = players.get_updated_from_token(auth_token)
        # TODO: check no battle currently

        logger.debug(f'New PVE bet from {player.id}, amount = {amount}.')

        # TODO: method for bet pve create
        meta_bet = rewards.create_bet(player, amount)
        pve_battle = create_pve_battle(player=player, max_score=settings.pve_bets_max_score, meta_bet=meta_bet)
        bet_info = PveBetInfo(
            battle_id=pve_battle.id,
            pay_tx=TxData(
                amount_micros=meta_bet.amount_micros, asa_id=META_ASA_ID,
                receiver_address=TREASURY_ADDRESS,
                note=f'{entity_id_to_metabattle_id("bet", meta_bet.id)}'
            )
        )
        return response(result=bet_info)
    except MetaError as e:
        return response(error=e)
    except Exception:
        raise


@app.post('/pve/bet/verify', tags=['PVE'])
@wrap_exceptions
async def verify_pve_bet_and_start_battle(
        auth_token: str,
        battle_id: str,
        amount: float,
        pay_txid: str
) -> MetaResponse[PveBattleInfo]:
    try:
        player = players.get_updated_from_token(auth_token)
        pve_battle = db.pve_battles.get_by_primary_key(battle_id)
        if pve_battle.has_started():
            raise MetaExceptions.BATTLE_STARTED

        logger.debug(f'Verifying PVE bet for {player.id}, battle_id = {battle_id}, amount = {amount}.')

        meta_bet = rewards.verify_bet(player, amount, pay_txid)
        pve_battle.meta_bet = meta_bet.to_info()
        db.pve_battles.update(pve_battle)

        return response(pve_battle.to_info())
    except MetaError as e:
        return response(error=e)
    except Exception:
        raise


class PlayerStats(BaseModel):
    id: str
    name: str | None = None
    pve_count: int
    pve_won: int


@app.get('/pve/leaderboard', tags=['PVE'])
@wrap_exceptions
async def get_pve_leaderboard(max_count: int | None = None) -> list[PlayerStats]:
    all_players = db.players.get_all()
    player_infos = []
    for player in all_players:
        player_infos.append(PlayerStats(
            id=player.id,
            name=player.name,
            pve_count=player.pve_count,
            pve_won=player.pve_won
        ))
    player_infos = sorted(player_infos, key=lambda p: p.pve_count, reverse=True)
    if max_count is not None:
        player_infos = player_infos[:max_count]
    return player_infos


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


def aggregate_reward_infos(sent_rewards: list[MetaReward], failed_rewards: list[MetaReward]) -> dict:
    player_txns = {}
    total_amount = 0
    for reward in sent_rewards:
        player_txns.setdefault(reward.player_id, []).append(
            {
                'amount': reward.amount,
                'txid': reward.txid
            }
        )
        total_amount += reward.amount
    stats = {
        'sent_count': len(sent_rewards),
        'error_count': len(failed_rewards),
        'total_meta_amount': total_amount
    }
    logger.info(f'Rewards sent: {stats}')
    stats['sent_txns'] = player_txns
    return stats


@app.post('/rewards/resend', tags=['Rewards'])
@wrap_exceptions
async def resend_player_failed_rewards(password: str, player_id: str | None = None) -> dict:
    check_admin_password(password)
    player = players.get_updated(player_id)
    player_rewards = db.meta_rewards.get_many(player_id=player_id, txid=None)
    logger.info(f'Resending {len(player_rewards)} failed rewards for {player.id}...')

    sent_rewards = []
    failed_rewards = []
    total_amount = 0
    for reward in player_rewards:
        sent_reward = rewards.pay_meta_reward(player, reward)
        if sent_reward.txid is not None:
            sent_rewards.append(sent_reward)
        else:
            failed_rewards.append(sent_reward)
        total_amount += sent_reward.amount

    return aggregate_reward_infos(sent_rewards, failed_rewards)


@app.post('/rewards/resend/all', tags=['Rewards'])
@wrap_exceptions
async def resend_all_failed_rewards(password: str, max_count: int | None = None) -> dict:
    check_admin_password(password)
    pending_rewards = db.meta_rewards.get_many(txid=None)
    logger.info(f'In total {len(pending_rewards)} failed rewards...')
    if max_count is not None:
        pending_rewards = pending_rewards[:max_count]

    successful_rewards = []
    failed_rewards = []
    player_by_id = {}
    for reward in pending_rewards:
        player = player_by_id.get(reward.player_id)
        if player is None:
            player = players.get_updated(reward.player_id)
            player_by_id[player.id] = player

        sent_reward = rewards.pay_meta_reward(player, reward)
        if sent_reward.txid is not None:
            successful_rewards.append(sent_reward)
        else:
            failed_rewards.append(sent_reward)

    return aggregate_reward_infos(successful_rewards, failed_rewards)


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


# ADMIN API

@app.get('/status')
@wrap_exceptions
async def get_server_status(password: str) -> dict:
    check_admin_password(password)
    current_time = datetime.now()
    uptime = current_time - start_time
    return {
        'start_time': start_time,
        'current_time': current_time,
        'uptime': str(uptime),
        'api_version': app.version
    }


# MAIN

if __name__ == '__main__':
    if settings.migrate:
        migrate()

    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
