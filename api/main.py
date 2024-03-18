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
from api.game.model import Move, Battle, BattleRound, RoundResult
from api.game.pve import create_pve, PC_ID, process_pve_battle_by_id, calculate_pve_delay_seconds, update_pve
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.model import Player, MetaReward
from api.util import entity_id_to_metabattle_id
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.5.1',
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


class MetaBetPayment(BaseModel):
    amount: float
    transfer_txid: str


class PveParams(BaseModel):
    paid_meta_bet: MetaBetPayment | None = None


@app.post('/pve/start', tags=['PVE'])
@wrap_exceptions
async def start_new_pve_battle(
        auth_token: str,
        params: PveParams | None = None
) -> PveStart:
    player = players.get_from_token(auth_token)
    player_delay = calculate_pve_delay_seconds(player)
    if player_delay is not None:
        raise HTTPException(status_code=420, detail=f'PVE is not available for {player_delay} seconds!')
    logger.debug(f'New PVE battle for {player.id}, params = {params}.')

    meta_bet = None
    if params is not None and params.paid_meta_bet is not None:
        meta_bet = rewards.verify_bet(player, params.paid_meta_bet.amount, params.paid_meta_bet.transfer_txid)

    battle = create_pve(player=player, max_score=settings.pve_max_score, meta_bet=meta_bet)
    logger.debug(f'New PVE battle created: {battle.to_dict()}')

    return PveStart.from_battle(battle)


class PveRound(BaseModel):
    move: Move
    pc_move: Move
    score: int
    pc_score: int
    result: RoundResult

    @classmethod
    def from_battle_round(cls, battle_round: BattleRound) -> 'PveRound':
        if battle_round.winner_id is None:
            result = RoundResult.DRAW
        else:
            result = RoundResult.LOSE if battle_round.winner_id == PC_ID else RoundResult.WIN
        return cls(
            move=battle_round.p1_move,
            pc_move=battle_round.p2_move,
            score=battle_round.p1_score,
            pc_score=battle_round.p2_score,
            result=result
        )


class PveEnd(BaseModel):
    result: RoundResult
    meta_earned: float | None = None
    score: int
    pc_score: int


class PveBattle(BaseModel):
    rounds: list[PveRound]
    end: PveEnd | None = None


def build_pve_battle_response(battle: Battle | None) -> PveBattle | None:
    if battle is None:
        return None
    rounds = [PveRound.from_battle_round(r) for r in battle.rounds]
    end = None
    if battle.result is not None:
        end = PveEnd(
            result=RoundResult.WIN if battle.winner_id == battle.p1_id else RoundResult.LOSE,
            meta_earned=battle.result.meta_earned,
            score=battle.rounds[-1].p1_score,
            pc_score=battle.rounds[-1].p2_score
        )
    return PveBattle(rounds=rounds, end=end)


@app.post('/pve/round', tags=['PVE'])
@wrap_exceptions
async def process_pve_battle_round(
        auth_token: str,
        battle_id: str,
        move: Move
) -> PveBattle:
    player = players.get_updated_from_token(auth_token)
    logger.debug(f'PVE round for user {player.id}, battle {battle_id}, player_move = {move}.')
    battle = process_pve_battle_by_id(battle_id, player, move)
    return build_pve_battle_response(battle)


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
        delay_before_next_pve_seconds=calculate_pve_delay_seconds(player),
        current_battle_id=player.current_battle_id
    )


@app.get('/player/current-pve', tags=['Player'])
@wrap_exceptions
async def get_player_current_battle(auth_token: str) -> PveBattle | None:
    player = players.get_from_token(auth_token)
    if player.current_battle_id is None:
        return None
    current_pve = db.battles.get_by_primary_key(player.current_battle_id)
    return build_pve_battle_response(current_pve)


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


@app.post('/entities', tags=['Admin'])
@wrap_exceptions
async def get_any_entities_by_dict(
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


@app.post('/entities/count', tags=['Admin'])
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
    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
