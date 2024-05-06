import logging
import traceback
from datetime import datetime
from functools import wraps
from typing import TypeVar, Annotated

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException, Depends
from starlette.middleware.cors import CORSMiddleware

from api.database import db
from api.database.model.players import Player, PlayerInfo, MetaRewardInfo
from api.database.model.pve_battles import PveBattleInfo
from api.database.model.rewards import MetaBetInfo
from api.process import players, rewards, auth
from api.background import start_bg_tasks
from core.classes import MetaError, ErrorCode
from api.database.model.battles import Move
from api.process.pve_battles import create_pve_battle, process_pve_round, process_pve_timeout, reward_to_info
from api.migration import migrate
from env import settings


# TODO: create app in separate file
app = FastAPI(
    title='MetaBattle API',
    version='0.8.3',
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


# Helpers

def get_player_by_token(auth_token: str) -> Player:
    return players.get_updated_player_from_token(auth_token)


ResultT = TypeVar('ResultT')


class MetaResponse[ResultT](BaseModel):
    result: ResultT | None = None
    error: MetaError | None = None


def response[T](result: T | None = None, error: MetaError | None = None) -> MetaResponse[T]:
    return MetaResponse[T](result=result, error=error)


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


# TODO: fix and use
# def return_meta_response(result_type: Type[T]):
#     def decorator(handler: Callable[..., T]) -> Callable[..., MetaResponse[T]]:
#         @wraps(handler)
#         async def wrapper(*args, **kwargs) -> MetaResponse[T]:
#             try:
#                 result: T = await handler(*args, **kwargs)
#                 return response(result=result)
#             except MetaError as e:
#                 logger.error(e.message)
#                 return response(error=e)
#             except Exception as e:
#                 logger.error(e, exc_info=True)
#                 return response(error=MetaError(
#                     code=ErrorCode.UNKNOWN,
#                     message=str(e)
#                 ))
#
#         return wrapper
#
#     return decorator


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
        player: Annotated[Player, Depends(get_player_by_token)]
) -> PveBattleInfo:
    if player.current_pve_battle is not None:
        raise HTTPException(status_code=420, detail=f'Already in PVE battle {player.current_pve_battle.id}!')
    if player.pve_delay_seconds is not None:
        raise HTTPException(status_code=420, detail=f'PVE is not available for {player.pve_delay_seconds} seconds!')

    logger.debug(f'Create PVE battle for {player.id}!')

    pve_battle = create_pve_battle(player=player, max_score=settings.pve_max_score)
    logger.debug(f'New PVE battle created, id = {pve_battle.id}')

    return pve_battle.to_info()


@app.post('/pve/round', tags=['PVE'])
@wrap_exceptions
async def process_pve_battle_round(
        player: Annotated[Player, Depends(get_player_by_token)],
        move: Move
) -> PveBattleInfo:
    if player.current_pve_battle is None:
        raise HTTPException(status_code=420, detail=f'No active PVE battle for {player.id}!')

    pve_battle = db.pve_battles.get_by_primary_key(player.current_pve_battle.id)
    if pve_battle.meta_bet_info is not None and pve_battle.meta_bet_info.txid is None:
        raise HTTPException(status_code=420, detail=f'PVE bet is not verified yet!')

    logger.debug(f'PVE round for user {player.id}, battle {player.current_pve_battle.id}, player_move = {move}.')

    pve_battle = process_pve_round(pve_battle, player, move)
    return pve_battle.to_info()


@app.post('/pve/bet/create', tags=['PVE'])
@wrap_exceptions
async def place_pve_bet_and_create_battle(
        player: Annotated[Player, Depends(get_player_by_token)],
        amount: float
) -> MetaResponse[MetaBetInfo]:
    try:
        if player.current_pve_battle is not None:
            raise MetaError(
                code=ErrorCode.ALREADY_IN_A_BATTLE,
                message=f'Already in PVE battle {player.current_pve_battle.id}!'
            )

        if amount > settings.pve_bets_max_amount:
            raise MetaError(
                code=ErrorCode.BET_AMOUNT_TOO_BIG,
                message=f'Max bet is {settings.pve_bets_max_amount} $META!'
            )

        logger.debug(f'New PVE bet from {player.id}, amount = {amount}.')

        meta_bet = rewards.create_bet(player, amount)
        pve_battle = create_pve_battle(player=player, max_score=settings.pve_bets_max_score, meta_bet=meta_bet)
        return response(result=pve_battle.meta_bet_info)
    except MetaError as e:
        return response(error=e)
    except Exception:
        raise


@app.post('/pve/bet/verify', tags=['PVE'])
@wrap_exceptions
async def verify_pve_bet_and_start_battle(
        player: Annotated[Player, Depends(get_player_by_token)],
        amount: float,
        pay_txid: str
) -> MetaResponse[PveBattleInfo]:
    try:
        if amount > settings.pve_bets_max_amount:
            raise MetaError(
                code=ErrorCode.BET_AMOUNT_TOO_BIG,
                message=f'Max bet is {settings.pve_bets_max_amount} $META!'
            )

        if player.current_pve_battle is None:
            raise MetaError(
                code=ErrorCode.NOT_IN_A_BATTLE,
                message=f'Player {player.id} is not in a battle!'
            )

        # throws exception if not found
        pve_battle = db.pve_battles.get_by_primary_key(player.current_pve_battle.id)

        if pve_battle.has_started():
            raise MetaError(
                code=ErrorCode.BATTLE_ALREADY_STARTED,
                message=f'Battle {player.current_pve_battle.id} is already started!'
            )

        logger.debug(f'Verifying PVE bet for {player.id}, battle_id = {player.current_pve_battle.id}, amount = {amount}.')

        meta_bet = rewards.verify_bet(player, amount, pay_txid)

        pve_battle.meta_bet_info = meta_bet.to_info()
        db.pve_battles.update(pve_battle)

        player.current_pve_battle = pve_battle.to_info()
        db.players.update(player)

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
    meta_earned: float


@app.post('/pve/timeout', tags=['PVE'])
@wrap_exceptions
async def end_battle_because_of_timeout(player: Annotated[Player, Depends(get_player_by_token)]) -> PlayerInfo:
    if player.current_pve_battle is None:
        raise HTTPException(status_code=420, detail=f'No active PVE battle for {player.id}!')

    pve_battle = db.pve_battles.get_by_primary_key(player.current_pve_battle.id)

    logger.debug(f'PVE battle timeout for {player.id}, battle {player.current_pve_battle.id}.')

    player = process_pve_timeout(pve_battle, player)
    return player.to_info()


# TODO: rename to /pve/lead and change api call on front
@app.get('/pve/simple/leaderboard', tags=['PVE'])
@wrap_exceptions
async def get_pve_leaderboard(max_count: int | None = None) -> list[PlayerStats]:
    # TODO: optimize
    all_players = db.players.get_all()
    player_infos = []
    for player in all_players:
        player_infos.append(PlayerStats(
            id=player.id,
            name=player.show_name,
            pve_count=player.pve_stats.battles,
            pve_won=player.pve_stats.won,
            meta_earned=player.pve_stats.meta_earned
        ))
    player_infos = sorted(player_infos, key=lambda p: p.meta_earned, reverse=True)
    if max_count is not None:
        player_infos = player_infos[:max_count]
    return player_infos


# TODO: rename to /pve/bets/lead and change api call on front
@app.get('/pve/leaderboard', tags=['PVE'])
@wrap_exceptions
async def get_pve_leaderboard(max_count: int | None = None) -> list[PlayerStats]:
    # TODO: optimize
    all_players = db.players.get_all()
    player_infos = []
    for player in all_players:
        player_infos.append(PlayerStats(
            id=player.id,
            name=player.show_name,
            pve_count=player.pve_bet_stats.battles,
            pve_won=player.pve_bet_stats.won,
            meta_earned=player.pve_bet_stats.meta_earned
        ))
    player_infos = sorted(player_infos, key=lambda p: p.meta_earned, reverse=True)
    if max_count is not None:
        player_infos = player_infos[:max_count]
    return player_infos


# PLAYER API

@app.post('/player/', tags=['Player'])
@wrap_exceptions
async def get_player_by_auth_token_or_wallet(auth_token: str | None = None, player_id: str | None = None) -> PlayerInfo:
    if auth_token is None and player_id is None:
        raise HTTPException(status_code=400, detail='Either auth_token or player_id must be provided!')

    if auth_token is not None:
        player = players.get_updated_player_from_token(auth_token)
    else:
        player = players.get_updated_player_by_id(player_id)

    pending_rewards = db.meta_rewards.get_many(player_id=player.id, txid=None)
    if len(pending_rewards) > 0:
        player.pending_rewards = [reward_to_info(r) for r in pending_rewards]
        db.players.update(player)

    return player.to_info()


# REWARDS API

def check_admin_password(password: str) -> None:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail='Wrong admin password!')


@app.post('/rewards/resend', tags=['Rewards'])
@wrap_exceptions
async def resend_player_failed_rewards(player: Annotated[Player, Depends(get_player_by_token)]) -> dict:
    sent_rewards = []
    failed_rewards = []
    for pending_reward_info in player.pending_rewards:
        meta_reward = db.meta_rewards.get_by_primary_key(pending_reward_info.id)
        sent_reward = rewards.pay_meta_reward(player, meta_reward, wait_rounds=settings.tx_wait_rounds)
        if sent_reward.txid is not None:
            sent_rewards.append(sent_reward)
        else:
            failed_rewards.append(sent_reward)

    if len(sent_rewards) > 0:
        player.pending_rewards = [reward_to_info(r) for r in failed_rewards]
        db.players.update(player)

    return {
        'sent': [reward_to_info(r) for r in sent_rewards],
        'failed': [reward_to_info(r) for r in failed_rewards]
    }


@app.post('/rewards/resend/all', tags=['Rewards'])
@wrap_exceptions
async def resend_all_failed_rewards(password: str, max_count: int | None = None) -> dict:
    check_admin_password(password)
    return await rewards.resend_all_failed_rewards(max_count)


# DB API

class DbGetParams(BaseModel):
    collection_name: str
    query: dict = {}
    show_last_cnt: int | None = None
    reverse: bool = False


@app.post('/db/find', tags=['DB'])
@wrap_exceptions
async def get_entities_by_dict_query(
        password: str,
        params: DbGetParams
) -> list[dict]:
    check_admin_password(password)
    collection = db.get_collection_by_name(params.collection_name)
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
    collection = db.get_collection_by_name(params.collection_name)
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

    with start_bg_tasks():
        uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
