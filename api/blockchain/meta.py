import logging

from algosdk import transaction

from api.blockchain import algod_client, TREASURY_ADDRESS, TREASURY_PRIVATE_KEY
from api.blockchain.base import TxInfo, get_transfer_info_with_wait, TX_WAIT_ROUNDS
from api.classes import MetaError
from api.classes.meta_exception import ErrorCode

META_DECIMALS = 6
META_MULTIPLIER = 10 ** META_DECIMALS
META_ASA_ID = 712012773


logger = logging.getLogger(__name__)


def amount_to_micros(amount: float) -> int:
    return int(amount * META_MULTIPLIER)


def micros_to_amount(micros: int) -> float:
    return micros / META_MULTIPLIER


def send(address: str, amount: float, note: str | None = None, wait_rounds: int | None = None) -> str:
    logger.debug(f'Sending {amount} META to {address}!')
    amount_micros = amount_to_micros(amount)

    params = algod_client.suggested_params()
    unsigned_txn = transaction.AssetTransferTxn(
        sender=TREASURY_ADDRESS,
        sp=params,
        receiver=address,
        amt=amount_micros,
        index=META_ASA_ID,
        note=note
    )
    signed_txn = unsigned_txn.sign(TREASURY_PRIVATE_KEY)
    txid = algod_client.send_transaction(signed_txn)

    if wait_rounds is not None:
        _ = get_transfer_info_with_wait(txid, wait_rounds=wait_rounds)

    return txid


def send_with_wait(address: str, amount: float, note: str | None = None, wait_rounds: int = TX_WAIT_ROUNDS) -> TxInfo:
    txid = send(address, amount, note)
    return get_transfer_info_with_wait(txid, wait_rounds=wait_rounds)


def verify_transfer(sender: str, receiver: str, txid: str, amount: float) -> TxInfo:
    tx_info = get_transfer_info_with_wait(txid)

    # TODO: use exact comparison
    amount_micros = amount_to_micros(amount)

    if tx_info.sender == sender and tx_info.receiver == receiver and tx_info.amount == amount_micros and tx_info.asa_id == META_ASA_ID:
        return tx_info

    raise MetaError(
        ErrorCode.INVALID_TX,
        f'Invalid transfer: [{tx_info.sender} -> {tx_info.receiver}: {tx_info.amount} of asa_id={tx_info.asa_id} (txid: {txid})] != '
        f'[{sender} -> {receiver}: {amount_micros} of asa_id={META_ASA_ID}]'
    )


def is_opted_in(address: str) -> bool:
    account_info = algod_client.account_info(address)
    for account in account_info.get('assets', []):
        if account['asset-id'] == META_ASA_ID:
            return True
    return False
