import requests

NFDOMAINS_URL = 'https://api.nf.domains'


def get_address_domain(address: str) -> str | None:
    url = f'{NFDOMAINS_URL}/nfd/lookup?address={address}'
    response = requests.get(url)
    if response.status_code != 200:
        return None
    response_json = response.json()
    return response_json[address]['name']
