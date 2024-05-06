import logging
import random

from api.database import db
from api.database.model.players import Player
from api.database.model.rewards import MetaReward, MetaBet, TxData
from api.process.players import get_updated_player_by_id
from core.blockchain import TREASURY_ADDRESS, meta
from core.blockchain.meta import META_ASA_ID
from core.classes import MetaError, ErrorCode
from core.util import entity_id_from_metabattle_id, entity_id_to_metabattle_id, get_uuid
from env import settings


logger = logging.getLogger(__name__)


TX_NOTE_PREFIXES = [
    'GODLIKE DANCE',
    'You are the BEST',
    'From Cometa with ❤️',
    'You are a LEGEND',
    'Enjoy you day',
    'Your day gonna be successful now',
    'You are the KING',
    'GETTING RICH',
    'You are genius'
]


def get_tx_note_text(player_name: str) -> str:
    text_prefix = random.choice(TX_NOTE_PREFIXES)
    return f'{text_prefix}, {player_name}!'


def pay_meta_reward(player: Player, meta_reward: MetaReward, wait_rounds: int | None = None) -> MetaReward:
    if not player.meta_opted_in:
        logger.error(f'Not opted in for META, cannot pay META to {player.id}')
        return meta_reward

    try:
        txid = meta.send(
            player.id,
            meta_reward.amount,
            note=get_tx_note_text(player.name),
            wait_rounds=wait_rounds
        )
        meta_reward.txid = txid
        db.meta_rewards.update(meta_reward)
    except Exception as e:
        logger.error(f'Failed to send META reward, but it saved in DB. Error: {e}', exc_info=True)

    return meta_reward


def pay_meta(player: Player, battle_id: str, amount: float, bet_id: str | None = None) -> MetaReward:
    if db.meta_rewards.exists(battle_id=battle_id):
        raise MetaError(
            code=ErrorCode.REWARD_ALREADY_PAID,
            message=f'Reward for battle {battle_id} is already paid!'
        )

    reward = MetaReward(
        player_id=player.id,
        battle_id=battle_id,
        amount=amount,
        bet_id=bet_id
    )
    db.meta_rewards.create(reward)

    return pay_meta_reward(player, reward)


def create_bet(player: Player, amount: float, battle_id: str | None = None) -> MetaBet:
    logger.debug(f'Creating bet for {player.id} with {amount} META')

    # TODO: refactor — create without id exposed
    meta_bet_id = get_uuid()
    tx_data = TxData(
        amount_micros=meta.amount_to_micros(amount),
        asa_id=META_ASA_ID,
        receiver_address=TREASURY_ADDRESS,
        note=entity_id_to_metabattle_id('meta_bets', meta_bet_id)
    )
    fee_amount = amount * settings.bet_fee_percent if settings.bet_fee_percent is not None else None
    meta_bet = MetaBet(
        id=meta_bet_id,
        player_id=player.id,
        amount=amount,
        tx_data=tx_data,
        battle_id=battle_id,
        fee_amount=fee_amount
    )
    db.meta_bets.create(meta_bet)
    return meta_bet


def verify_bet(player: Player, amount: float, txid: str) -> MetaBet:
    logger.debug(f'Verifying bet for {player.id} with {amount} META')
    if db.meta_bets.exists(pay_txid=txid):
        raise MetaError(
            code=ErrorCode.TX_ALREADY_RECORDED,
            message=f'Transaction {txid} already recorded!'
        )

    # TODO: refactor to use data from bet itself
    tx_info = meta.verify_transfer(
        sender=player.id,
        receiver=TREASURY_ADDRESS,
        txid=txid,
        amount=amount
    )
    meta_bet_id = entity_id_from_metabattle_id(tx_info.note)
    meta_bet = db.meta_bets.get_by_primary_key(meta_bet_id)
    meta_bet.txid = txid
    meta_bet.fee_amount = settings.bet_fee_percent * amount
    db.meta_bets.update(meta_bet)
    return meta_bet


def calculate_meta_prize_amount(player: Player, meta_bet: MetaBet | None = None) -> float:
    if meta_bet is not None:
        return meta_bet.total_amount * 2

    return settings.pve_meta_reward_amount if player.has_metapunks() else 0


def aggregate_reward_infos(sent_rewards: list[MetaReward], failed_rewards: list[MetaReward]) -> dict:
    player_txns = {}
    total_amount = 0
    for reward in sent_rewards:
        player_txns.setdefault(reward.player_id, []).append(
            {
                'amount': reward.amount,
                'txid': reward.txid
            }
        )
        total_amount += reward.amount
    stats = {
        'sent_count': len(sent_rewards),
        'error_count': len(failed_rewards),
        'total_meta_amount': total_amount
    }
    logger.info(f'Rewards sent: {stats}')
    stats['sent_txns'] = player_txns
    return stats


async def resend_failed_rewards(pending_rewards: list[MetaReward]) -> dict:
    successful_rewards = []
    failed_rewards = []
    player_by_id = {}
    for reward in pending_rewards:
        player = player_by_id.get(reward.player_id)
        if player is None:
            player = get_updated_player_by_id(reward.player_id)
            player_by_id[player.id] = player

        sent_reward = pay_meta_reward(player, reward, wait_rounds=settings.tx_wait_rounds)
        if sent_reward.txid is not None:
            successful_rewards.append(sent_reward)
        else:
            failed_rewards.append(sent_reward)

    return aggregate_reward_infos(successful_rewards, failed_rewards)


async def resend_failed_player_rewards(player: Player, pending_rewards: list[MetaReward]) -> dict:
    successful_rewards = []
    failed_rewards = []
    for reward in pending_rewards:
        sent_reward = pay_meta_reward(player, reward, wait_rounds=settings.tx_wait_rounds)
        if sent_reward.txid is not None:
            successful_rewards.append(sent_reward)
        else:
            failed_rewards.append(sent_reward)
    return aggregate_reward_infos(successful_rewards, failed_rewards)


async def resend_all_failed_rewards(max_count: int | None = None) -> dict:
    pending_rewards = db.meta_rewards.get_many(txid=None)
    logger.info(f'In total {len(pending_rewards)} failed rewards...')
    if max_count is not None:
        pending_rewards = pending_rewards[:max_count]

    return await resend_failed_rewards(pending_rewards)
