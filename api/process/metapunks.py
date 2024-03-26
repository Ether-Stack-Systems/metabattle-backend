import json
from dataclasses import dataclass

from dataclasses_json import dataclass_json

from core.blockchain import indexer_client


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
    punk_id = metapunk_info['punk_id']
    short_info = MetapunkInfo(
        metapunk_info['asset_id'],
        metapunk_info['name'],
        f'https://api.cometa.farm/images/metapunks/faces/{punk_id}.png',
        metapunk_info['model_3d_url']
    )
    metapunk_by_id[short_info.asa_id] = short_info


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
