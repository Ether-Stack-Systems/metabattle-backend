from dataclasses import dataclass
from enum import Enum

from algosdk import mnemonic, account, transaction
from algosdk.v2client import indexer, algod

from core.blockchain.util import decode_b64
from core.classes import MetaError, ErrorCode
from env import settings


TX_WAIT_ROUNDS = 4

TREASURY_PRIVATE_KEY = mnemonic.to_private_key(settings.algo_mnemonic)
TREASURY_ADDRESS = account.address_from_private_key(TREASURY_PRIVATE_KEY)

indexer_client: indexer.IndexerClient = indexer.IndexerClient(indexer_token=settings.algod_token,
                                                              indexer_address=settings.algo_indexer_address,
                                                              headers={
                                                                  'User-Agent': 'py-algorand-sdk',
                                                                  'x-algo-api-token': settings.algod_token
                                                              })

algod_client: algod.AlgodClient = algod.AlgodClient(settings.algod_token, settings.algod_address,
                                                    headers={
                                                        'User-Agent': 'py-algorand-sdk',
                                                        'x-algo-api-token': settings.algod_token
                                                    })


class TxType(str, Enum):
    PAYMENT = 'payment'
    ASSET_TRANSFER = 'asset-transfer'


@dataclass
class TxInfo:
    id: str
    sender: str
    receiver: str
    asa_id: int
    amount: int | None
    note: str | None
    confirmed_round: int | None


def get_tx_info_with_wait(txid: str, tx_type: TxType, timeout_rounds: int = TX_WAIT_ROUNDS) -> TxInfo:
    try:
        tx_response = transaction.wait_for_confirmation(algod_client, txid, timeout_rounds)
        tx_info = tx_response['txn']['txn']
    except Exception as e:
        raise MetaError(ErrorCode.TX_NOT_FOUND, f'Transaction with id = {txid} is not found: {e}')

    receiver = tx_info['rcv'] if tx_type == TxType.PAYMENT else tx_info['arcv']
    amount = None if tx_type == TxType.PAYMENT else tx_info['aamt']
    asa_id = 0 if tx_type == TxType.PAYMENT else tx_info['xaid']

    return TxInfo(
        id=txid,
        sender=tx_info['snd'],
        receiver=receiver,
        amount=amount,
        asa_id=asa_id,
        note=decode_b64(tx_info.get('note')),
        confirmed_round=tx_response['confirmed-round']
    )


def get_payment_info_with_wait(txid: str, wait_rounds: int = TX_WAIT_ROUNDS) -> TxInfo:
    return get_tx_info_with_wait(txid, TxType.PAYMENT, wait_rounds)


def get_transfer_info_with_wait(txid: str, wait_rounds: int = TX_WAIT_ROUNDS) -> TxInfo:
    return get_tx_info_with_wait(txid, TxType.ASSET_TRANSFER, wait_rounds)
