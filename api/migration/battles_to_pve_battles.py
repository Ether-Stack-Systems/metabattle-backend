# TODO: became obsolete after removing Battle class
#
# import logging
#
# from api.database import db
# from api.database.model.players import Player
# from api.database.model.rewards import MetaBetInfo
# from api.process.battles import get_round_result
# from api.process.rewards import calculate_meta_prize_amount
# from core.blockchain.meta import amount_to_micros
#
# logger = logging.getLogger(__name__)
#
#
# def battle_end_to_pve_end(result: BattleEnd | None) -> PveEnd | None:
#     if result is None:
#         return None
#     return PveEnd(
#         result=BattleResult.LOSE if result.winner_id == PC_ID else BattleResult.WIN,
#         score=result.p1_score,
#         pc_score=result.p2_score,
#         meta_earned=result.meta_earned
#     )
#
#
# def battle_round_to_pve_round(battle_round: BattleRound) -> PveRound:
#     return PveRound(
#         move=battle_round.p1_move,
#         pc_move=battle_round.p2_move,
#         score=battle_round.p1_score,
#         pc_score=battle_round.p2_score,
#         result=get_round_result(battle_round.p1_move, battle_round.p2_move)
#     )
#
#
# def battle_to_pve_battle(battle: Battle, player: Player) -> PveBattle:
#     meta_bet = None if battle.meta_bet is None else MetaBetInfo(
#         amount=battle.meta_bet.amount,
#         amount_micros=amount_to_micros(battle.meta_bet.amount),
#         id=battle.meta_bet.p1_bet_id,
#     )
#     pve_battle = PveBattle(
#         id=battle.id,
#         created=battle.created,
#         player_id=player.id,
#         max_score=battle.max_score,
#         meta_prize_amount=calculate_meta_prize_amount(player, battle.meta_bet),
#         meta_bet=meta_bet,
#         rounds=[battle_round_to_pve_round(r) for r in battle.rounds],
#         end=battle_end_to_pve_end(battle.result)
#     )
#     return pve_battle
#
#
# def migrate_battles_to_pve_battles():
#     pve_battles_count = db.pve_battles.count()
#     if pve_battles_count > 0:
#         logger.info('pve_battles collection is not empty. Skipping migration...')
#         return
#
#     logger.info('Migrating battles to pve_battles...')
#
#     battles = db.battles.get_all()
#     pve_battles = db.pve_battles.get_all()
#     pve_battle_ids = [pve_battle.id for pve_battle in pve_battles]
#     battles_to_migrate = [battle for battle in battles if battle.id not in pve_battle_ids]
#     logger.info(f'In total {len(battles)}, {len(battles_to_migrate)} battles to migrate.')
#
#     all_players = db.players.get_all()
#     player_by_id = {player.id: player for player in all_players}
#
#     migrated_cnt = 0
#     errors_cnt = 0
#     for battle in battles_to_migrate:
#         try:
#             player = player_by_id[battle.p1_id]
#             pve_battle = battle_to_pve_battle(battle, player)
#             db.pve_battles.create(pve_battle)
#             migrated_cnt += 1
#         except Exception as e:
#             errors_cnt += 1
#             logger.error(f'Failed to migrate battle {battle.id}. Error: {e}', exc_info=True)
#
#     logger.info(f'Migrated {migrated_cnt} battles, {errors_cnt} errors.')
