from algosdk import mnemonic, account
from algosdk.v2client import indexer, algod

from env import settings

indexer_client: indexer.IndexerClient = indexer.IndexerClient(indexer_token=settings.algod_token,
                                                              indexer_address=settings.algo_indexer_address)

algod_client: algod.AlgodClient = algod.AlgodClient(settings.algod_token, settings.algod_address,
                                                    headers={
                                                        'User-Agent': 'py-algorand-sdk',
                                                        'X-API-Key': settings.algod_token
                                                    })

treasury_private_key = mnemonic.to_private_key(settings.algo_mnemonic)
treasury_address = account.address_from_private_key(treasury_private_key)

print(f'Treasury address: {treasury_address}.')
