import argparse
from dataclasses import dataclass


LOCAL_AUTH_TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwbGF5ZXJfaWQiOiJJR0w1SkE1T1dYU0lMTUJKT1ZDNzVEVFVIREhXMkFBVDdNNTVHVk9HV05SRjVNUUZDRlY0VUFFRExJIiwidGltZXN0YW1wIjoxNzExMzc0MDg4fQ.08dV1jrfi0a_fkuaqyZH-8y9WBetO5-CUtuIg5hZPrI'


class ServerName:
    LOCAL = 'local'
    PROD = 'prod'
    DEV = 'dev'


def server_url_by_name(server_name: str) -> str:
    if server_name == ServerName.LOCAL:
        return 'http://localhost:5228'
    elif server_name == ServerName.DEV:
        return 'https://api.dev.metabattle.app'
    elif server_name == ServerName.PROD:
        return 'https://api.metabattle.app'
    else:
        raise ValueError(f'Unknown server: {server_name}')


def parse_command_line_args():
    parser = argparse.ArgumentParser(description='MetaBattle Test')

    parser.add_argument("--server", "-s", type=str, default=ServerName.LOCAL, help='Which server to test')
    parser.add_argument("--battles", "-b", type=int, default=1, help='Number of battles to play')
    parser.add_argument("--noauth", "-a", action='store_true', help='Skip auth step')
    parser.add_argument("--nopve", "-p", action='store_true', help='No pve battles')
    parser.add_argument("--nobets", "-n", action='store_true', help='No bets pve battles')

    return parser.parse_args()


@dataclass
class TestParams:
    api_url: str
    battle_count: int
    auth_token: str | None
    no_pve: bool = False
    no_bets: bool = False


def get_test_params() -> TestParams:
    args = parse_command_line_args()
    auth_token = LOCAL_AUTH_TOKEN if args.noauth and args.server == ServerName.LOCAL else None
    return TestParams(
        api_url=server_url_by_name(args.server),
        battle_count=args.battles,
        auth_token=auth_token,
        no_pve=args.nopve,
        no_bets=args.nobets
    )
