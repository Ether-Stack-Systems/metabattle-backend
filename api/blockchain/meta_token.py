import logging
from dataclasses import dataclass

from algosdk import transaction
from dataclasses_json import dataclass_json

from api.blockchain import algod_client, treasury_address, treasury_private_key, indexer_client
from api.blockchain.util import get_tx_note
from api.classes import MetaException

META_DECIMALS = 6
META_MULTIPLIER = 10 ** META_DECIMALS
META_ASA_ID = 712012773


logger = logging.getLogger(__name__)


def amount_to_micros(amount: float) -> int:
    return int(amount * META_MULTIPLIER)


def micros_to_amount(micros: int) -> float:
    return micros / META_MULTIPLIER


def send(address: str, amount: float, note: str | None = None) -> str | None:
    logger.info(f'Sending {amount} META to {address}!')
    amount_micros = amount_to_micros(amount)

    params = algod_client.suggested_params()
    unsigned_txn = transaction.AssetTransferTxn(
        sender=treasury_address,
        sp=params,
        receiver=address,
        amt=amount_micros,
        index=META_ASA_ID,
        note=note
    )
    signed_txn = unsigned_txn.sign(treasury_private_key)
    txid = algod_client.send_transaction(signed_txn)

    return txid

    # TODO: wait?
    # try:
    #     transaction.wait_for_confirmation(algod_client, txid, 3)
    #     return txid
    # except Exception as e:
    #     logger.error(e, exc_info=True)
    #     return None


@dataclass_json
@dataclass
class TransferInfo:
    txid: str
    asa_id: int
    amount_micros: int
    note: str | None


def verify_transfer(sender: str, receiver: str, txid: str, amount: float) -> TransferInfo:
    try:
        data = indexer_client.transaction(txid=txid)
    except Exception as e:
        raise MetaException(f'Failed to get tx {txid} from indexer: {e}')

    tx = data.get('transaction')
    if tx is None:
        raise MetaException(f'No tx with id {txid}!')

    tx_info = tx.get('asset-transfer-transaction')
    if tx_info is None:
        raise MetaException(f'Tx {txid} is not an asset transfer!')

    tx_sender = tx['sender']
    tx_amount = tx_info['amount']
    tx_receiver = tx_info['receiver']
    tx_asa_id = tx_info['asset-id']
    tx_note = get_tx_note(tx)

    # TODO: use exact comparison
    amount_micros = amount_to_micros(amount)

    if tx_sender == sender and tx_receiver == receiver and tx_amount == amount_micros and tx_asa_id == META_ASA_ID:
        return TransferInfo(
            txid=txid,
            asa_id=tx_asa_id,
            amount_micros=tx_amount,
            note=tx_note
        )

    raise MetaException(
        f'Invalid transfer: [{tx_sender} -> {tx_receiver}: {tx_amount} of asa_id={tx_asa_id} (txid: {txid})] != '
        f'[{sender} -> {receiver}: {amount_micros} of asa_id={META_ASA_ID}]'
    )


def is_opted_in(address: str) -> bool:
    account_info = algod_client.account_info(address)
    for account in account_info.get('assets', []):
        if account['asset-id'] == META_ASA_ID:
            return True
    return False
