import logging
import random
import traceback
from functools import wraps

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

from api import auth, db, players, rewards
from api.blockchain import treasury_address
from api.blockchain.meta_token import META_ASA_ID
from api.blockchain.model import MetaReward
from api.game.model import Move, Battle, RoundResult, PveBattleInfo, PveBattle, ALL_MOVES, \
    get_round_result, PveRound, PveEnd
from api.game.pve import create_pve, update_pve
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.migration import migrate
from api.model import Player
from api.util import entity_id_to_metabattle_id
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.6.0',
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

class PveStart(BaseModel):
    battle_id: str
    max_score: int
    meta_prize_amount: float

    @classmethod
    def from_battle(cls, battle: Battle) -> 'PveStart':
        # TODO: store it in battle
        meta_prize = settings.pve_meta_reward_amount if battle.meta_bet is None else battle.meta_bet.amount
        return cls(
            battle_id=battle.id,
            max_score=battle.max_score,
            meta_prize_amount=meta_prize
        )


@app.post('/pve/start', tags=['PVE'])
@wrap_exceptions
async def start_new_pve_battle(
        auth_token: str
) -> PveBattleInfo:
    player = players.get_updated_from_token(auth_token)
    if player.pve_delay_seconds is not None:
        raise HTTPException(status_code=420, detail=f'PVE is not available for {player.pve_delay_seconds} seconds!')
    logger.debug(f'New PVE battle for {player.id}!')

    battle = create_pve(player=player, max_score=settings.pve_max_score)
    logger.debug(f'New PVE battle created: {battle.to_dict()}')

    return battle.to_info()

# TODO: remove, preserve backwards compatibility
# @app.post('/pve/start', tags=['PVE'])
# @wrap_exceptions
# async def start_new_pve_battle(
#         auth_token: str,
#         params: PveParams | None = None
# ) -> PveBattleInfo:
#     player = players.get_updated_from_token(auth_token)
#     if player.pve_delay_seconds is not None:
#         raise HTTPException(status_code=420, detail=f'PVE is not available for {player_delay} seconds!')
#     logger.debug(f'New PVE battle for {player.id}, params = {params}.')
#
#     meta_bet = None
#     if params is not None and params.paid_meta_bet is not None:
#         meta_bet = rewards.verify_bet(player, params.paid_meta_bet.amount, params.paid_meta_bet.transfer_txid)
#
#     battle = create_pve(player=player, max_score=settings.pve_max_score, meta_bet=meta_bet)
#     logger.debug(f'New PVE battle created: {battle.to_dict()}')
#
#     return PveStart.from_battle(battle)


def update_pve_battle(pve_battle_id: str, pve_round: PveRound) -> PveBattle:
    pve_battle = db.pve_battles.get_by_primary_key(pve_battle_id)
    pve_battle.rounds.append(pve_round)

    if pve_round.score == pve_battle.max_score:
        pve_battle.end = PveEnd(
            result=RoundResult.WIN,
            score=pve_round.score,
            pc_score=pve_round.pc_score,
            meta_earned=pve_battle.meta_prize_amount
        )
    elif pve_round.pc_score == pve_battle.max_score:
        pve_battle.end = PveEnd(
            result=RoundResult.LOSE,
            score=pve_round.score,
            pc_score=pve_round.pc_score,
            meta_earned=None
        )

    db.pve_battles.update(pve_battle)
    return pve_battle


def pve_play_round(pve_info: PveBattleInfo, move: Move) -> PveBattle:
    pc_move = random.choice(ALL_MOVES)

    round_result = get_round_result(move, pc_move)
    score = 1 if round_result == RoundResult.WIN else 0
    pc_score = 1 if round_result == RoundResult.LOSE else 0
    if len(pve_info.rounds) > 0:
        score += pve_info.rounds[-1].score
        pc_score += pve_info.rounds[-1].pc_score

    pve_round = PveRound(
        move=move,
        pc_move=pc_move,
        result=round_result,
        score=score,
        pc_score=pc_score
    )
    pve_battle = update_pve_battle(pve_info.id, pve_round)

    # TODO: pay meta if ended

    return pve_battle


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

    pve_battle = pve_play_round(player.current_pve_battle, move)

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


@app.post('/pve/bet/confirm', tags=['Rewards'])
@wrap_exceptions
async def confirm_meta_bet(
        auth_token: str,
        battle_id: str,
        amount: float,
        pay_txid: str
) -> PveStart:
    player = players.get_from_token(auth_token)
    logger.debug(f'New PVE META bet for {player.id}, battle_id = {battle_id}, amount = {amount}.')

    battle = db.battles.get_by_primary_key(battle_id)
    if battle.has_started():
        raise HTTPException(status_code=420, detail=f'Battle {battle_id} has already started!')

    meta_bet = rewards.verify_bet(player, amount, pay_txid)
    battle = update_pve(battle, meta_bet)

    return PveStart.from_battle(battle)


# PLAYER API

class PlayerInfo(BaseModel):
    id: str
    name: str | None = None
    meta_opted_in: bool
    pve_count: int
    pve_won: int
    delay_before_next_pve_seconds: int | None = None
    current_battle_id: str | None = None


@app.get('/player/', tags=['Player'])
@wrap_exceptions
async def get_player_by_auth_token(auth_token: str) -> PlayerInfo:
    player = players.get_updated_from_token(auth_token)

    return PlayerInfo(
        id=player.id,
        name=player.name,
        meta_opted_in=player.meta_opted_in,
        pve_count=player.pve_count,
        pve_won=player.pve_won,
        delay_before_next_pve_seconds=player.pve_delay_seconds,
        current_battle_id=player.current_battle_id
    )


@app.get('/player/current-pve', tags=['Player'])
@wrap_exceptions
async def get_player_current_battle(auth_token: str) -> PveBattleInfo | None:
    player = players.get_updated_from_token(auth_token)
    return player.current_pve_battle


@app.get('/player/metapunks', tags=['Player'])
@wrap_exceptions
async def get_player_metapunks(player_id: str) -> list[MetapunkInfo]:
    return get_wallet_metapunks(player_id)


# ADMIN API

def check_admin_password(password: str) -> None:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail='Wrong admin password!')


@app.get('/battle/', tags=['Admin'])
@wrap_exceptions
async def get_battle_by_id(password: str, battle_id: str) -> Battle | None:
    check_admin_password(password)
    return db.battles.get_by_primary_key(battle_id)


@app.get('/players', tags=['Admin'])
@wrap_exceptions
async def get_all_players(password: str) -> list[Player]:
    check_admin_password(password)
    return db.players.get_all()


@app.get('/battles', tags=['Admin'])
@wrap_exceptions
async def get_all_battles(password: str) -> list[Battle]:
    check_admin_password(password)
    return db.battles.get_all()


@app.post('/player/resend_rewards', tags=['Admin'])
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


# TODO: admin methods to simulate several games in a row

if __name__ == '__main__':
    migrate()

    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
