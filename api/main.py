import logging
import traceback
from datetime import timedelta, datetime
from functools import wraps

import uvicorn
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

from api import auth, db, players, rewards
from api.game.model import Move, Battle, BattleRound, RoundResult
from api.game.pve import create_pve, PC_ID, process_pve_battle_by_id
from api.metapunks import MetapunkInfo, get_wallet_metapunks
from api.model import Player, MetaReward
from env import settings

app = FastAPI(
    title='MetaBattle API',
    version='0.5.0',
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


class MetaBetInfo(BaseModel):
    amount: float
    transfer_txid: str


class PveParams(BaseModel):
    meta_bet: MetaBetInfo | None = None


@app.post('/pve/start', tags=['PVE'])
@wrap_exceptions
async def start_new_pve_battle(
        auth_token: str,
        params: PveParams | None = None
) -> PveStart:
    player = players.get_from_token(auth_token)

    logger.debug(f'New PVE battle for {player.id}, params = {params}.')
    battle = create_pve(player, max_score=settings.pve_max_score)
    logger.debug(f'New PVE battle created: {battle.id}')

    return PveStart(battle_id=battle.id, max_score=battle.max_score)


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


def build_pve_battle_response(battle: Battle) -> PveBattle:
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
    player = players.get_from_token(auth_token)
    logger.debug(f'PVE round for user {player.id}, battle {battle_id}, player_move = {move}.')
    battle = process_pve_battle_by_id(battle_id, player, move)
    return build_pve_battle_response(battle)


# PLAYER API

class PlayerInfo(BaseModel):
    id: str
    name: str | None = None
    meta_opted_in: bool
    pve_count: int
    pve_won: int
    delay_before_next_pve_seconds: int | None = None


def is_able_to_pve_nft(player: Player) -> bool:
    if len(player.metapunk_ids) == 0:
        return True

    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period

    for metapunk_id in player.metapunk_ids:
        nft_battle_count = db.metapunk_battles.count(
            metapunk_id=metapunk_id,
            created={'$gt': from_time, '$lt': to_time}
        )
        if nft_battle_count >= settings.pve_battles_limit:
            return False

    return True


def calculate_pve_delay_nft(player: Player) -> timedelta | None:
    if len(player.metapunk_ids) == 0:
        return None

    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    delay = None

    for metapunk_id in player.metapunk_ids:
        nft_battles = db.metapunk_battles.get_many(
            metapunk_id=metapunk_id,
            created={'$gt': from_time, '$lt': to_time}
        )
        if len(nft_battles) < settings.pve_battles_limit:
            continue

        the_battle = nft_battles[-settings.pve_battles_limit]
        battle_delay = to_time - the_battle.created
        if delay is None or battle_delay > delay:
            delay = battle_delay

    return delay


def is_able_to_pve(player: Player) -> bool:
    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    player_battle_count = db.battles.count(
        p1_id=player.id,
        created={'$gt': from_time, '$lt': to_time}
    )
    logger.debug(f'Player {player.id} has {player_battle_count} battles in the last {settings.pve_limit_period}.')
    return player_battle_count < settings.pve_battles_limit


def calculate_pve_delay(player: Player) -> timedelta | None:
    to_time = datetime.now()
    from_time = to_time - settings.pve_limit_period
    player_battles = db.battles.get_many(
        p1_id=player.id,
        created={'$gt': from_time, '$lt': to_time}
    )
    if len(player_battles) < settings.pve_battles_limit:
        return None

    the_battle = player_battles[-settings.pve_battles_limit]
    return to_time - the_battle.created


def calculate_pve_delay_seconds(player: Player) -> int | None:
    player_is_able = is_able_to_pve(player)
    nft_is_able = is_able_to_pve_nft(player)
    if player_is_able and nft_is_able:
        return None

    if not player_is_able:
        delay = calculate_pve_delay(player)
    else:
        delay = calculate_pve_delay_nft(player)

    return None if delay is None else int(delay.total_seconds())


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
        delay_before_next_pve_seconds=calculate_pve_delay_seconds(player)
    )


@app.get('/player/battle', tags=['Player'])
@wrap_exceptions
async def get_player_current_battle(auth_token: str) -> Battle | None:
    player = players.get_from_token(auth_token)
    if player.current_battle_id is None:
        return None
    return db.battles.get_by_primary_key(player.current_battle_id)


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


@app.post('/player/resend_rewards')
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


class PlayerStats(BaseModel):
    id: str
    name: str | None = None
    pve_count: int
    pve_won: int


@app.get('/pve/leaderboard', tags=['Admin'])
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


# TODO: admin methods to simulate several games in a row

if __name__ == '__main__':
    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
