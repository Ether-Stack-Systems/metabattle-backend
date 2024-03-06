from api import db
from api.game.model import Battle, BattlePlayer, BattleRound, Move, get_winner_id


def create_battle(p1_id: str, p2_id: str, max_score: int = 1, meta_bet: float | None = None) -> Battle:
    battle = Battle(
        p1=BattlePlayer(id=p1_id),
        p2=BattlePlayer(id=p2_id),
        max_score=max_score,
        meta_bet=meta_bet
    )
    db.battles.create(battle)
    return battle


def get_round(p1_id: str, p1_move: Move, p2_id: str, p2_move: Move) -> BattleRound:
    winner_id = get_winner_id(p1_id, p1_move, p2_id, p2_move)
    return BattleRound(p1_move=p1_move, p2_move=p2_move, winner_id=winner_id)


def update_battle(battle: Battle, round: BattleRound) -> Battle:
    battle.rounds.append(round)

    if round.winner_id == battle.p1.id:
        battle.p1.score += 1
    elif round.winner_id == battle.p2.id:
        battle.p2.score += 1

    if battle.p1.score == battle.max_score:
        battle.winner_id = battle.p1.id
    elif battle.p2.score == battle.max_score:
        battle.winner_id = battle.p2.id

    return battle


def process_battle_round(battle_id: str, p1_move: Move, p2_move: Move) -> Battle:
    battle = db.battles.get_by_primary_key(battle_id)
    if battle.winner_id is not None:
        raise ValueError(f'Battle {battle_id} is already finished')

    round = get_round(battle.p1.id, p1_move, battle.p2.id, p2_move)
    battle = update_battle(battle, round)
    db.battles.update(battle)
    return battle
