from datetime import datetime

import requests
from algosdk import mnemonic, transaction, account
from algosdk.v2client import algod

# Configure Algorand client
algod_address = "https://mainnet-api.algonode.network"  # Replace with your Algorand node API address
algod_client = algod.AlgodClient("", algod_address)

LOCAL_API_URL = "http://localhost:5228"
SERVER_API_URL = "https://api.metabattle.app"

BATTLES_TO_PLAY = 3
AUTH_TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwbGF5ZXJfaWQiOiJJR0w1SkE1T1dYU0lMTUJKT1ZDNzVEVFVIREhXMkFBVDdNNTVHVk9HV05SRjVNUUZDRlY0VUFFRExJIiwidGltZXN0YW1wIjoxNzExMzc0MDg4fQ.08dV1jrfi0a_fkuaqyZH-8y9WBetO5-CUtuIg5hZPrI'

base_url = LOCAL_API_URL

# TEST acc
player_mnemonic = "come neither teach balance situate dragon between absent mule leader west mask blanket option deny south health update now upon biology luxury loud absorb seminar"

player_private_key = mnemonic.to_private_key(player_mnemonic)
player_address = account.address_from_private_key(player_private_key)


def test_api_flow(battles_to_play: int, auth_token: str | None):
    print(f'\nAuth + Play {battles_to_play} PvE Battles!\n')
    print(f"Player address: {player_address}\n")

    if auth_token is None:
        # Get verification code
        response = requests.post(f"{base_url}/auth/verify", params={"algo_address": player_address})
        verification_code = response.json()["verification_code"]
        print(f"Verification code: {verification_code}")

        # Build and sign verification transaction
        params = algod_client.suggested_params()
        note = f"{verification_code}"
        unsigned_txn = transaction.PaymentTxn(player_address, params, player_address, 0, None, note)
        signed_txn = unsigned_txn.sign(player_private_key)
        verification_txid = algod_client.send_transaction(signed_txn)
        print(f"Verification transaction sent with txid: {verification_txid}")

        # Get authentication token
        response = requests.post(f"{base_url}/auth/token", params={
            "algo_address": player_address,
            "verification_txid": verification_txid
        })
        auth_token = response.json()["access_token"]

    print(f"\nAuth token: {auth_token}")

    battles_played = 0
    start_time = datetime.now()
    print(f"\nStarting {battles_to_play} PVE battles, time = {start_time}", "\n")

    try:
        for i in range(battles_to_play):
            # Start a new PVE battle
            response = requests.post(f"{base_url}/pve/start", params={"auth_token": auth_token})

            if response.status_code == 420:
                print(f"Error starting PVE #{i}:\n{response.json()}, {response}, {response.text}")
                break

            battle_info = response.json()
            print(f"PVE battle #{i + 1}:\n{battle_info}\n")
            battle_id = battle_info["id"]

            while True:
                move = "rock"  # Example move

                # Send the move to the API
                response = requests.post(f"{base_url}/pve/round", params={
                    "auth_token": auth_token,
                    "battle_id": battle_id,
                    "move": move
                })
                battle_state = response.json()
                last_round = battle_state['rounds'][-1]
                print(f"Round played. Me {last_round['score']} — {last_round['pc_score']} PC")

                if battle_state.get("end") is not None:
                    # Battle has ended
                    result = battle_state["end"]["result"]
                    meta_earned = battle_state["end"]["meta_earned"]
                    battles_played += 1
                    print(f"\nBattle ended. Result: {result}, META earned: {meta_earned}", "\n\n")
                    break
    except Exception as e:
        print(f'Error: {e}')

    end_time = datetime.now()
    print(f"Finished {battles_played} PVE battles, time = {end_time}, elapsed = {end_time - start_time}", "\n")


if __name__ == "__main__":
    import sys

    # TODO: refactor arg parsing to use lib

    battles_to_play = BATTLES_TO_PLAY
    auth_token = None
    if len(sys.argv) > 1:
        first_arg = sys.argv[1]
        if first_arg == '--no-auth':
            auth_token = AUTH_TOKEN
        else:
            battles_to_play = int(sys.argv[1])

        if len(sys.argv) > 2:
            second_arg = sys.argv[2]
            if second_arg == '--no-auth':
                auth_token = AUTH_TOKEN
            else:
                battles_to_play = int(sys.argv[2])

    test_api_flow(battles_to_play, auth_token)
