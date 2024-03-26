import requests
import algosdk
from algosdk import mnemonic, transaction
from algosdk.v2client import algod

algod_address = "https://mainnet-api.algonode.network"
algod_client = algod.AlgodClient("", algod_address)

base_url = "http://localhost:5228"
META_ASA_ID = 712012773

# TEST acc
player_mnemonic = "come neither teach balance situate dragon between absent mule leader west mask blanket option deny south health update now upon biology luxury loud absorb seminar"
player_private_key = mnemonic.to_private_key(player_mnemonic)
player_address = algosdk.account.address_from_private_key(player_private_key)


def send_payment(receiver_address, amount, note):
    params = algod_client.suggested_params()
    unsigned_txn = algosdk.transaction.AssetTransferTxn(
        sender=player_address,
        sp=params,
        receiver=receiver_address,
        amt=amount,
        index=META_ASA_ID,
        note=note
    )
    signed_txn = unsigned_txn.sign(player_private_key)
    txid = algod_client.send_transaction(signed_txn)
    print(f"Payment sent with txid = {txid}")
    return txid


BATTLES_TO_PLAY = 3

# uncomment not to spend time on auth
# AUTH_TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJwbGF5ZXJfaWQiOiJJR0w1SkE1T1dYU0lMTUJKT1ZDNzVEVFVIREhXMkFBVDdNNTVHVk9HV05SRjVNUUZDRlY0VUFFRExJIiwidGltZXN0YW1wIjoxNzExMzc0MDg4fQ.08dV1jrfi0a_fkuaqyZH-8y9WBetO5-CUtuIg5hZPrI'
AUTH_TOKEN = None


def test_api_flow(battles_to_play: int):
    print(f'Auth + Play {battles_to_play} PvE Bet Battles!\n\n')
    print(f'Player address: {player_address}\n\n')
    auth_token = AUTH_TOKEN

    if auth_token is None:
        response = requests.post(f"{base_url}/auth/verify", params={"algo_address": player_address})
        verification_code = response.json()["verification_code"]
        print(f"Verification code: {verification_code}")

        params = algod_client.suggested_params()
        note = f"{verification_code}"
        unsigned_txn = transaction.PaymentTxn(player_address, params, player_address, 0, None, note)
        signed_txn = unsigned_txn.sign(player_private_key)
        verification_txid = algod_client.send_transaction(signed_txn)
        print(f"Verification transaction sent with txid: {verification_txid}")

        try:
            transaction.wait_for_confirmation(algod_client, verification_txid, 4)
        except Exception as e:
            print(e)
            exit(1)

        response = requests.post(f"{base_url}/auth/token", params={
            "algo_address": player_address,
            "verification_txid": verification_txid
        })
        auth_token = response.json()["access_token"]

    print(f"Authentication token: {auth_token}", "\n")

    for i in range(battles_to_play):
        print(f"\n#{i + 1} BATTLE")
        amount = i + 1
        response = requests.post(f"{base_url}/pve/bet/create?auth_token={auth_token}&amount={amount}")
        result = response.json()["result"]
        print(result)
        pay_tx_info = result["pay_tx"]
        battle_id = result["battle_id"]
        print(f"\nMETA bet pay tx:\n{pay_tx_info}\n")

        pay_txid = send_payment(pay_tx_info["receiver_address"], pay_tx_info["amount_micros"], pay_tx_info["note"])

        # TODO: case where no verify was called but still battle start called

        _ = requests.post(f"{base_url}/pve/bet/verify?auth_token={auth_token}&battle_id={battle_id}&amount={amount}&pay_txid={pay_txid}")
        print("\nMETA bet verified. Battle started.", "\n")

        while True:
            move = "rock"

            response = requests.post(f"{base_url}/pve/round?auth_token={auth_token}&battle_id={battle_id}&move={move}")
            battle_state = response.json()

            last_round = battle_state['rounds'][-1]
            print(f"#{len(battle_state['rounds'])} Round: me {last_round['score']} — {last_round['pc_score']} pc.")

            if battle_state.get("end") is not None:
                result = battle_state["end"]["result"]
                meta_earned = battle_state["end"]["meta_earned"]
                print(f"Battle ended. Result: {result}, META earned: {meta_earned}.\n")
                break


if __name__ == "__main__":
    import sys

    battles_to_play = BATTLES_TO_PLAY
    if len(sys.argv) > 1:
        battles_to_play = int(sys.argv[1])

    test_api_flow(battles_to_play)
