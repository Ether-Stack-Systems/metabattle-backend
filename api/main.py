import logging
from typing import Annotated

import uvicorn
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException, Depends
from starlette.middleware.cors import CORSMiddleware
from uvicorn.logging import ColourizedFormatter

from api import auth
from api.db import Player
from api.util import get_uuid
from env import settings


app = FastAPI(
    title='MetaBattle API',
    version='0.1.0'
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl='/auth/oauth2'
)

logging.getLogger('connectionpool').setLevel(logging.INFO)
logger = logging.getLogger(__name__)


# TODO: check, fix
# @app.middleware("http")
# async def log_requests(request: Request, call_next):
#     logger.debug(f'{request.method} {request.url.path}')
#     if request.headers:
#         logger.debug(f'Headers: {request.headers}')
#     if request.path_params:
#         logger.debug(f'Path params: {request.path_params}')
#     if request.query_params:
#         logger.debug(f'Query params: {request.query_params}')
#     try:
#         request_body = await request.json()
#         if request_body:
#             logger.debug(f'Body:\n{json.dumps(request_body, indent=2, default=str)}')
#     except Exception as e:
#         pass
#
#     start_time = time.time()
#     response = await call_next(request)
#     process_time = time.time() - start_time
#
#     logger.debug(f'{request.method} {response.status_code}, {process_time * 1000:.2f}ms')
#     return response


def get_player_by_token(
        token: Annotated[str, Depends(oauth2_scheme)]
) -> Player:
    try:
        return auth.player_from_token(token)
    except Exception as e:
        logger.error(e)
        raise HTTPException(status_code=401, detail=str(e))


class AuthVerification(BaseModel):
    verification_code: str
    algo_address: str


@app.post('/auth/verify', tags=['Auth'])
async def handle_auth_verification(algo_address: str) -> AuthVerification:
    challenge = auth.get_verification(algo_address)
    return AuthVerification(
        challenge_code=challenge.challenge_code,
        algo_address=challenge.algo_address
    )


class AuthToken(BaseModel):
    access_token: str
    token_type: str


@app.post('/auth/token', tags=['Auth'])
async def handle_auth_token(
        algo_address: str,
        verification_txid: str
) -> AuthToken:
    # try:
    #     if challenge_txid != settings.admin_password:
    #         # omit challenge if admin
    #         auth.check_challenge(algo_address, challenge_txid)
    # except Exception as e:
    #     logger.exception(e)
    #     raise e
    #
    # return AuthToken(
    #     access_token=auth.generate_jwt_token(algo_address),
    #     token_type='bearer'
    # )
    return AuthToken(
        access_token=auth.generate_jwt_token(algo_address),
        token_type='bearer'
    )


# BATTLES API

class BattleState(BaseModel):
    battle_id: str


@app.post('/battles/pve/start', tags=['Battle'])
async def handle_start_pve_battle(
        auth_token: str
) -> BattleState:
    battle_id = f'pidor-{get_uuid()}'
    return BattleState(battle_id=battle_id)


# ADMIN

# TODO: remove password, check admin from token
def check_admin(password: str) -> None:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail='Wrong password')


@app.post('/auth/oauth2')
async def handle_validate_oauth2(
        form_data: Annotated[OAuth2PasswordRequestForm, Depends()]
) -> AuthToken:
    algo_address = form_data.username
    challenge_txid = form_data.password
    return await handle_auth_token(algo_address, challenge_txid)


LOG_FORMAT = '[%(asctime)s][%(levelname)s][%(name)s] %(message)s'
LOG_DATE_FORMAT = '%I:%M:%S'
logging.basicConfig(
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
    level=settings.log_level
)


@app.on_event('startup')
async def startup_event():
    console_formatter = ColourizedFormatter(
        fmt=LOG_FORMAT,
        datefmt=LOG_DATE_FORMAT,
        use_colors=True
    )
    logging.getLogger('uvicorn.access').handlers[0].setFormatter(console_formatter)


if __name__ == '__main__':
    uvicorn.run('api.main:app', host='0.0.0.0', port=settings.server_port, workers=settings.workers_num)
