from tests.bet_pve_battles import run_pve_bets_battles
from tests.pve_battles import run_pve_battles
from tests.util import get_test_params


if __name__ == "__main__":
    params = get_test_params()
    print(f'Test params: {params}')

    if not params.no_pve:
        run_pve_battles(params.api_url, params.battle_count, params.auth_token)

    if not params.no_bets:
        run_pve_bets_battles(params.api_url, params.battle_count, params.auth_token)
