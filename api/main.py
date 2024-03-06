import logging
import traceback
from functools import wraps

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

from api import auth, db, rewards
from api.game.model import Move, Battle, BattleRound
from api.game.pve import create_pve, process_pve_round, PC_ID
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.model import Player
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.4.0',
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
            msg = f'{e}\n{full_traceback}'
            logger.error(msg)
            raise HTTPException(status_code=420, detail=f'Internal Error: {msg}')
    return wrapper


# AUTH API

class AuthVerificationCode(BaseModel):
    algo_address: str
    verification_code: str


@app.post('/auth/verify', tags=['Auth'])
@wrap_exceptions
async def handle_auth_verification(algo_address: str) -> AuthVerificationCode:
    # TODO: implement FastAPI middleware for logging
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
async def handle_auth_token(
        algo_address: str,
        verification_txid: str
) -> AuthToken:
    logger.debug(f'Getting token for {algo_address}, txid: {verification_txid}...')

    auth_token = auth.get_auth_token(algo_address, verification_txid)
    return AuthToken(
        access_token=auth_token,
        token_type='bearer'
    )


# BATTLE API

class BattleStart(BaseModel):
    battle_id: str
    enemy_id: str


@app.get('/battle/', tags=['Battle'])
@wrap_exceptions
async def handle_get_battle_by_id(battle_id: str) -> Battle | None:
    return db.battles.get_by_primary_key(battle_id)


# [deprecated] PVE Battle API

@app.post('/battles/pve/new', tags=['Battle'])
@wrap_exceptions
async def handle_new_pve_battle(
        auth_token: str,
        max_score: int = 1
) -> BattleStart:
    logger.debug(f'Creating new PVE battle for {auth_token}, max_score: {max_score}...')

    # TODO: move to def args with FastAPI Depends feature
    player = auth.player_from_token(auth_token)
    if player.current_battle_id is not None:
        raise HTTPException(status_code=400, detail='Already in battle!')
    logger.debug(f'Player {player.id} is ready for a new battle!')

    battle = create_pve(player_id=player.id, max_score=max_score)

    # TODO: handle the case when it wasn't updated (so we don't have current_battle_id and may think there is no battle)
    player.current_battle_id = battle.id
    db.players.update(player)

    logger.debug(f'New battle created: {battle.id}')

    return BattleStart(enemy_id=battle.p2.id, battle_id=battle.id)


class PveBattleRound(BaseModel):
    player_move: Move
    pc_move: Move
    winner: str | None = None

    @classmethod
    def from_battle_round(cls, battle_round: BattleRound) -> 'PveBattleRound':
        # TODO: refactor this
        winner = None
        if battle_round.winner_id is not None:
            winner = 'pc' if battle_round.winner_id == 'pc' else 'player'
        return cls(
            player_move=battle_round.p1_move,
            pc_move=battle_round.p2_move,
            winner=winner
        )


class PveBattleResult(BaseModel):
    winner: str
    meta_earned: int = 0


class PveBattleInfo(BaseModel):
    player_score: int
    pc_score: int
    rounds: list[PveBattleRound]
    result: PveBattleResult | None = None

    @classmethod
    def from_battle(cls, battle: Battle) -> 'PveBattleInfo':
        # TODO: refactor this
        result = None
        if battle.winner_id is not None:
            winner = 'pc' if battle.winner_id == 'pc' else 'player'
            result = PveBattleResult(
                winner=winner,
                meta_earned=settings.pve_meta_reward_amount if winner == 'player' else 0
            )
        return cls(
            player_score=battle.p1.score,
            pc_score=battle.p2.score,
            rounds=[PveBattleRound.from_battle_round(r) for r in battle.rounds],
            result=result
        )


def record_player_pve(battle: Battle, player: Player) -> Player:
    player.pve_count += 1
    player.current_battle_id = None
    if battle.winner_id == player.id:
        player.pve_won += 1
    db.players.update(player)
    return player


@app.post('/battles/pve/round', tags=['Battle'])
@wrap_exceptions
async def handle_pve_battle_round(
        auth_token: str,
        battle_id: str,
        player_move: Move
) -> PveBattleInfo:
    logger.debug(f'Processing PVE round for {auth_token}, battle: {battle_id}, move: {player_move}...')

    # TODO: move to def args with FastAPI Depend feature
    player = auth.player_from_token(auth_token)
    if player.current_battle_id != battle_id:
        raise HTTPException(status_code=400, detail=f'{player.name} current battle is None, not {battle_id}!')

    logger.debug(f'Player {player.id} is in battle {battle_id}!')

    battle = process_pve_round(battle_id, player_move)
    if battle.is_ended():
        _ = record_player_pve(battle, player)

    return PveBattleInfo.from_battle(battle)


# PVE API

@app.post('/pve/start', tags=['PVE'])
@wrap_exceptions
async def handle_pve_start(
        auth_token: str,
        # meta_bet: float | None = None
) -> BattleStart:
    # TODO: implement betting
    meta_bet = None

    # TODO: move to def args with FastAPI Depends feature
    player = auth.player_from_token(auth_token)
    if player.current_battle_id is not None:
        raise HTTPException(status_code=400, detail='Already in battle!')
    logger.debug(f'New PVE battle for {player.id}, meta_bet = {meta_bet}.')

    battle = create_pve(player_id=player.id, meta_bet=meta_bet, max_score=settings.pve_max_score)

    # TODO: handle the case when it wasn't updated (so we don't have current_battle_id and may think there is no battle)
    player.current_battle_id = battle.id
    db.players.update(player)

    logger.debug(f'New PVE battle created: {battle.id}')

    return BattleStart(enemy_id=PC_ID, battle_id=battle.id)


class PveRound(BaseModel):
    player_move: Move
    pc_move: Move
    winner_id: str | None = None

    @classmethod
    def from_battle_round(cls, battle_round: BattleRound) -> 'PveRound':
        return cls(
            player_move=battle_round.p1_move,
            pc_move=battle_round.p2_move,
            winner_id=battle_round.winner_id
        )


class PveResult(BaseModel):
    winner_id: str
    meta_earned: float | None = None


class PveBattle(BaseModel):
    player_score: int
    pc_score: int
    rounds: list[PveRound]
    result: PveResult | None = None


def process_pve_battle(battle: Battle, player: Player) -> PveBattle:
    result = None
    if battle.is_ended():
        _ = record_player_pve(battle, player)
        meta_earned = None
        if battle.winner_id == player.id:
            meta_earned = rewards.pay_meta(player, battle).amount
        result = PveResult(
            winner_id=battle.winner_id,
            meta_earned=meta_earned
        )
    return PveBattle(
        player_score=battle.p1.score,
        pc_score=battle.p2.score,
        rounds=[PveRound.from_battle_round(r) for r in battle.rounds],
        result=result
    )


@app.post('/pve/round', tags=['PVE'])
@wrap_exceptions
async def handle_pve_round(
        auth_token: str,
        battle_id: str,
        player_move: Move
) -> PveBattle:
    # TODO: move to def args with FastAPI Depend feature
    player = auth.player_from_token(auth_token)
    if player.current_battle_id != battle_id:
        raise HTTPException(status_code=400, detail=f'{player.name} current battle is None, not {battle_id}!')
    logger.debug(f'PVE round for user {player.id}, battle {battle_id}, player_move = {player_move}.')

    battle = process_pve_round(battle_id, player_move)
    return process_pve_battle(battle, player)


# PLAYER API

@app.get('/player/', tags=['Player'])
@wrap_exceptions
async def handle_get_player(auth_token: str) -> Player:
    player = auth.player_from_token(auth_token)
    return player


@app.get('/player/battle', tags=['Player'])
@wrap_exceptions
async def handle_get_current_battle(auth_token: str) -> Battle | None:
    player = auth.player_from_token(auth_token)
    if player.current_battle_id is None:
        return None
    return db.battles.get_by_primary_key(player.current_battle_id)


@app.get('/player/metapunks', tags=['Player'])
@wrap_exceptions
async def handle_get_player_metapunks(player_id: str) -> list[MetapunkInfo]:
    return get_wallet_metapunks(player_id)


# ADMIN API

def check_admin_password(password: str) -> None:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail='Wrong admin password!')


@app.get('/players', tags=['Admin'])
@wrap_exceptions
async def handle_get_players(password: str) -> list[Player]:
    check_admin_password(password)
    return db.players.get_all()


@app.get('/battles', tags=['Admin'])
@wrap_exceptions
async def handle_get_battles(password: str) -> list[Battle]:
    check_admin_password(password)
    return db.battles.get_all()


if __name__ == '__main__':
    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
