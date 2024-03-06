import base64
import logging
import time
from dataclasses import dataclass

import algosdk
from algosdk.v2client import indexer, algod
from dataclasses_json import dataclass_json
from fastapi import HTTPException
from jose import jwt

from api import db
from api.blockchain import nfdomains
from api.db import Player, AuthVerification
from api.util import get_uuid
from env import settings

ALGORITHM = 'HS256'
indexer_client = indexer.IndexerClient(indexer_token=settings.algod_token,
                                       indexer_address=settings.algo_indexer_address)
algod_client = algod.AlgodClient(settings.algod_token, settings.algod_address,
                                 headers={
                                     'User-Agent': 'py-algorand-sdk',
                                     'X-API-Key': settings.algod_token
                                 })
logger = logging.getLogger(__name__)


@dataclass_json
@dataclass
class JwtPayload:
    player_id: str
    timestamp: int


def decode_jwt_token(token: str) -> JwtPayload:
    payload_dict = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
    return JwtPayload.from_dict(payload_dict)


def get_or_create_player(algo_address: str) -> Player:
    player = db.players.get_by_primary_key(algo_address, throw_ex=False)
    if player is None:
        player_nfd = nfdomains.get_address_domain(algo_address)
        player = Player(id=algo_address, name=player_nfd or algo_address)
        db.players.create(player)
    return player


def generate_jwt_token(algo_address: str) -> str:
    player = get_or_create_player(algo_address)
    payload = JwtPayload(player_id=player.id, timestamp=int(time.time()))
    player.auth_token = jwt.encode(payload.to_dict(), settings.jwt_secret_key, algorithm=ALGORITHM)
    db.players.update(player)
    return player.auth_token


def player_from_token(token: str) -> Player:
    payload = decode_jwt_token(token)
    player = db.players.get_by_primary_key(payload.player_id)
    if player.auth_token != token:
        raise HTTPException(status_code=401, detail=f'Invalid token for player {player.id}')
    return player


def verify_token(token: str) -> None:
    _ = player_from_token(token)


def get_verification(algo_address: str) -> AuthVerification:
    active_verification = db.auth_verifications.get_one(algo_address=algo_address, sign_txid=None)
    if active_verification is None:
        active_verification = AuthVerification(algo_address=algo_address, verification_code=get_uuid())
        db.auth_verifications.create(active_verification)
    return active_verification


def check_verification(algo_address: str, verification_txid: str) -> AuthVerification:
    active_verification = db.auth_verifications.get_one(algo_address=algo_address, sign_txid=None)
    if active_verification is None:
        raise HTTPException(status_code=404, detail=f'No active challenge for {algo_address}')

    algosdk.transaction.wait_for_confirmation(algod_client, verification_txid, 4)
    data = indexer_client.transaction(txid=verification_txid)
    transaction = data.get('transaction')
    if transaction is None:
        raise HTTPException(status_code=404, detail=f'No tx with id {verification_txid}')
    if transaction['sender'] != algo_address:
        raise HTTPException(status_code=400, detail=f'Wrong sender for tx {verification_txid}')
    note_b64 = transaction.get('note')
    if note_b64 is None:
        raise HTTPException(status_code=400, detail=f'No note for tx {verification_txid}')

    bytes_repr = bytes(note_b64, encoding='utf-8')
    decoded_string = base64.b64decode(bytes_repr)
    note_text = str(decoded_string, encoding='utf-8')

    if note_text != active_verification.verification_code:
        logger.error(
            f'Wrong challenge code for tx {verification_txid}: {note_text} != {active_verification.verification_code}'
        )
        raise HTTPException(status_code=400, detail=f'Wrong challenge code for tx {verification_txid}')

    active_verification.sign_txid = verification_txid
    db.auth_verifications.update(active_verification)

    return active_verification


def get_auth_token(algo_address: str, verification_txid: str) -> str:
    if verification_txid == settings.admin_password:
        # no verification saved if admin access
        auth_token = generate_jwt_token(algo_address)
    else:
        verification = check_verification(algo_address, verification_txid)
        auth_token = generate_jwt_token(algo_address)
        verification.auth_token = auth_token
        db.auth_verifications.update(verification)
    return auth_token
