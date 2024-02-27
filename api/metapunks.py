import json
from dataclasses import dataclass

from algosdk.v2client import indexer
from dataclasses_json import dataclass_json

from env import settings


@dataclass_json
@dataclass
class MetapunkInfo:
    asa_id: int
    name: str
    image_url: str
    model_url: str


metapunks_json = json.load(open('metapunks_list.json'))
metapunk_by_id = {}

for id, metapunk_info in metapunks_json.items():
    short_info = MetapunkInfo(
        metapunk_info['asset_id'],
        metapunk_info['name'],
        metapunk_info['main_url'],
        metapunk_info['model_3d_url']
    )
    metapunk_by_id[short_info.asa_id] = short_info


indexer_client = indexer.IndexerClient(indexer_token=settings.algod_token, indexer_address=settings.algo_indexer_address)


def get_wallet_metapunks(address: str) -> list[MetapunkInfo]:
    data = indexer_client.lookup_account_assets(address)
    assets = data.get('assets')
    if assets is None:
        return []
    metapunks = []
    for asset in assets:
        asa_id = asset['asset-id']
        amount = asset['amount']
        if asa_id in metapunk_by_id and amount > 0:
            metapunks.append(metapunk_by_id[asa_id])
    return metapunks
