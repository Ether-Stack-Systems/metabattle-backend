from datetime import datetime

import requests
from algosdk import mnemonic, transaction, account
from algosdk.v2client import algod

# Configure Algorand client
algod_address = "https://mainnet-api.algonode.network"  # Replace with your Algorand node API address
algod_client = algod.AlgodClient("", algod_address)

LOCAL_API_URL = "http://localhost:5228"
SERVER_API_URL = "https://api.metabattle.app"

base_url = SERVER_API_URL

# TEST acc
# player_mnemonic = "come neither teach balance situate dragon between absent mule leader west mask blanket option deny south health update now upon biology luxury loud absorb seminar"

# Cometa 2
player_mnemonic = "gather price stand index about slide ozone lunar equip pluck day pull aerobic priority stamp success diagram harsh little city tiny hard mobile about alone"

player_private_key = mnemonic.to_private_key(player_mnemonic)
player_address = account.address_from_private_key(player_private_key)
print(f"Player address: {player_address}")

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

# Wait for transaction confirmation
try:
    transaction.wait_for_confirmation(algod_client, verification_txid, 4)
except Exception as e:
    print(e)
    exit(1)

# Get authentication token
response = requests.post(f"{base_url}/auth/token", params={
    "algo_address": player_address,
    "verification_txid": verification_txid
})
auth_token = response.json()["access_token"]
print(f"Authentication token: {auth_token}")

BATTLES_TO_PLAY = 1000
battles_played = 0
start_time = datetime.now()
print(f"Starting {BATTLES_TO_PLAY} PVE battles, time = {start_time}", "\n")

try:
    for i in range(BATTLES_TO_PLAY):
        # Start a new PVE battle
        # TODO: remove after API migration
        response = requests.post(f"{base_url}/pve/start", params={"auth_token": auth_token})

        if response.status_code == 420:
            print(f"Error starting PVE #{i}: {response.json()}, {response}, {response.text}")
            break

        battle_info = response.json()
        print(f"PVE battle #{i + 1} started: {battle_info}")
        battle_id = battle_info["id"]
        print(f"PVE battle #{i + 1} started with ID: {battle_id}")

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
                print(f"Battle ended. Result: {result}, META earned: {meta_earned}", "\n\n")
                break
except Exception as e:
    print(f'Error: {e}')

end_time = datetime.now()
print(f"Finished {battles_played} PVE battles, time = {end_time}, elapsed = {end_time - start_time}", "\n")
