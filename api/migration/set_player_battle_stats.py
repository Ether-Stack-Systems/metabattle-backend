from api.database import db
from api.database.model.battles import BattleResult
from api.database.model.players import Player
from api.database.model.pve_battles import PveBattle


def update_battle_stats(player: Player) -> Player:
    if player.pve_stats.battles > 0 or player.pve_bet_stats.battles > 0:
        print(f'Skipping player {player.id} because they already have stats.')
        return player

    player_battles: list[PveBattle] = db.pve_battles.get_many(player_id=player.id)
    print(f'Player {player.id} has {len(player_battles)} battles.')

    for battle in player_battles:
        if battle.end is None:
            continue
        if battle.meta_bet_info is None:
            player.pve_stats.battles += 1
            if battle.end.result == BattleResult.WIN:
                player.pve_stats.won += 1
                if battle.end.meta_earned is not None:
                    player.pve_stats.meta_earned += battle.end.meta_earned
        else:
            player.pve_bet_stats.battles += 1
            if battle.end.result == BattleResult.WIN:
                player.pve_bet_stats.won += 1
                player.pve_bet_stats.meta_earned += battle.meta_prize_amount - battle.meta_bet_info.amount
            else:
                player.pve_bet_stats.meta_earned -= battle.meta_bet_info.amount
    db.players.update(player)
    return player


def set_battles_stats() -> None:
    players = db.players.get_all()
    print(f'Migrating {len(players)} players...')
    updated_players = []
    for player in players:
        if player.pve_stats.battles > 0 or player.pve_bet_stats.battles > 0:
            print(f'Skipping player {player.id} because they already have stats.')
            continue

        player_battles: list[PveBattle] = db.pve_battles.get_many(player_id=player.id)
        print(f'Player {player.id} has {len(player_battles)} battles.')

        for battle in player_battles:
            if battle.end is None:
                continue
            if battle.meta_bet_info is None:
                player.pve_stats.battles += 1
                if battle.end.result == BattleResult.WIN:
                    player.pve_stats.won += 1
                    if battle.end.meta_earned is not None:
                        player.pve_stats.meta_earned += battle.end.meta_earned
            else:
                player.pve_bet_stats.battles += 1
                if battle.end.result == BattleResult.WIN:
                    player.pve_bet_stats.won += 1
                    player.pve_bet_stats.meta_earned += battle.meta_prize_amount - battle.meta_bet_info.amount
                else:
                    player.pve_bet_stats.meta_earned -= battle.meta_bet_info.amount
        db.players.update(player)
        updated_players.append(player)

    print(f'Updated {len(updated_players)} players.')

