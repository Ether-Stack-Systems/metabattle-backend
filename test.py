# GENERATED WITH CLAUDE HELP

import requests
import algosdk
from algosdk import mnemonic, transaction
from algosdk.v2client import algod

# Configure Algorand client
algod_address = "https://mainnet-api.algonode.network"  # Replace with your Algorand node API address
algod_client = algod.AlgodClient("", algod_address)

# API base URL
base_url = "http://localhost:5228"

# Player authentication token (replace with your actual token)
auth_token = ""
META_ASA_ID = 712012773

# Function to send a payment transaction
def send_payment(sender_private_key, receiver_address, amount, note):
    sender_address = algosdk.account.address_from_private_key(sender_private_key)
    params = algod_client.suggested_params()
    unsigned_txn = algosdk.transaction.AssetTransferTxn(
        sender=sender_address,
        sp=params,
        receiver=receiver_address,
        amt=amount,
        index=META_ASA_ID,
        note=note
    )
    signed_txn = unsigned_txn.sign(sender_private_key)
    txid = algod_client.send_transaction(signed_txn)
    print(f"Payment sent with txid: {txid}")
    return txid

# Create a new PVE battle
# response = requests.post(f"{base_url}/pve/start", json={}, headers={"Authorization": f"Bearer {auth_token}"})
response = requests.post(f"{base_url}/pve/start?auth_token={auth_token}")
battle_id = response.json()["battle_id"]
print(f"New PVE battle created with ID: {battle_id}", "\n")

# Place a META bet
amount = 10.0  # Amount to bet
# response = requests.post(f"{base_url}/pve/bet/place", json={"battle_id": battle_id, "amount": amount}, headers={"Authorization": f"Bearer {auth_token}"})
response = requests.post(f"{base_url}/pve/bet/place?auth_token={auth_token}&battle_id={battle_id}&amount={amount}")
pay_tx_info = response.json()["pay_tx"]
print(f"META bet placed. Payment transaction info: {pay_tx_info}", "\n")
print()

# Send the payment transaction
sender_mnemonic = ""  # Replace with your actual private key
sender_private_key = mnemonic.to_private_key(sender_mnemonic)
pay_txid = send_payment(sender_private_key, pay_tx_info["receiver_address"], pay_tx_info["amount_micros"], pay_tx_info["note"])

try:
    transaction.wait_for_confirmation(algod_client, pay_txid, 4)
except Exception as e:
    print(e)
    exit(1)

# Confirm the META bet
# response = requests.post(f"{base_url}/pve/bet/confirm", json={"battle_id": battle_id, "amount": amount, "pay_txid": pay_txid}, headers={"Authorization": f"Bearer {auth_token}"})
response = requests.post(f"{base_url}/pve/bet/confirm?auth_token={auth_token}&battle_id={battle_id}&amount={amount}&pay_txid={pay_txid}")
print("META bet confirmed.", "\n")

# Play the PVE battle rounds until the end
while True:
    # Make a move (replace with your actual move selection logic)
    move = "rock"  # Example move

    # Send the move to the API
    # response = requests.post(f"{base_url}/pve/round", json={"battle_id": battle_id, "move": move}, headers={"Authorization": f"Bearer {auth_token}"})
    response = requests.post(f"{base_url}/pve/round?auth_token={auth_token}&battle_id={battle_id}&move={move}")
    battle_state = response.json()

    print(f"Round played. Battle state: {battle_state}", "\n")

    if battle_state.get("end") is not None:
        # Battle has ended
        result = battle_state["end"]["result"]
        meta_earned = battle_state["end"]["meta_earned"]
        print(f"Battle ended. Result: {result}, META earned: {meta_earned}")
        break
