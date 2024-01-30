import logging

from algosdk import mnemonic, account, transaction
from algosdk.v2client.algod import AlgodClient

from env import settings


META_DECIMALS = 6
META_ASA_ID = 712012773


algod_client = AlgodClient(settings.algod_token, settings.algod_address,
                           headers={
                               'User-Agent': 'py-algorand-sdk',
                               'X-API-Key': settings.algod_token
                           })
private_key = mnemonic.to_private_key(settings.algo_mnemonic)
public_key = account.address_from_private_key(private_key)

logger = logging.getLogger(__name__)


def send_meta_token(address: str, amount: float, note: str | None = None) -> str | None:
    logger.info(f'Sending {amount} META to {address}!')
    amount_micros = int(amount * (10 ** META_DECIMALS))

    params = algod_client.suggested_params()
    unsigned_txn = transaction.AssetTransferTxn(
        sender=public_key,
        sp=params,
        receiver=address,
        amt=amount_micros,
        index=META_ASA_ID,
        note=note
    )
    signed_txn = unsigned_txn.sign(private_key)
    txid = algod_client.send_transaction(signed_txn)

    try:
        transaction.wait_for_confirmation(algod_client, txid, 4)
        return txid
    except Exception as e:
        logger.error(e, exc_info=True)
        return None
