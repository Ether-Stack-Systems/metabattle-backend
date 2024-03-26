from api.database import db
from api.database.model.battles import Battle, BattleMetaBet, Move, BattleRound, BattleEnd
from api.process.battles import get_winner_id


def create_battle(p1_id: str, p2_id: str, max_score: int = 1, meta_bet: BattleMetaBet | None = None) -> Battle:
    battle = Battle(
        p1_id=p1_id,
        p2_id=p2_id,
        max_score=max_score,
        meta_bet=meta_bet
    )
    db.battles.create(battle)
    return battle


def build_round(
        p1_id: str,
        p1_move: Move,
        p2_id: str,
        p2_move: Move,
        previous_round: BattleRound | None = None
) -> BattleRound:
    p1_score = 0
    p2_score = 0
    if previous_round is not None:
        p1_score = previous_round.p1_score
        p2_score = previous_round.p2_score

    winner_id = get_winner_id(p1_id, p1_move, p2_id, p2_move)

    if winner_id == p1_id:
        p1_score += 1
    elif winner_id == p2_id:
        p2_score += 1

    return BattleRound(
        p1_move=p1_move,
        p2_move=p2_move,
        winner_id=winner_id,
        p1_score=p1_score,
        p2_score=p2_score
    )


def update_battle(battle: Battle, round: BattleRound) -> Battle:
    battle.rounds.append(round)

    # TODO: refactor
    if round.p1_score == battle.max_score:
        battle.result = BattleEnd(winner_id=battle.p1_id,
                                  p1_score=round.p1_score,
                                  p2_score=round.p2_score,
                                  meta_earned=None
                                  )
    elif round.p2_score == battle.max_score:
        battle.result = BattleEnd(winner_id=battle.p2_id,
                                  p1_score=round.p1_score,
                                  p2_score=round.p2_score,
                                  meta_earned=None
                                  )

    db.battles.update(battle)
    return battle


def process_battle_round(battle: Battle, p1_move: Move, p2_move: Move) -> Battle:
    previous_round = battle.rounds[-1] if len(battle.rounds) > 0 else None
    current_round = build_round(battle.p1_id, p1_move, battle.p2_id, p2_move, previous_round=previous_round)
    battle = update_battle(battle, current_round)
    return battle


def process_battle_round_by_id(battle_id: str, p1_move: Move, p2_move: Move) -> Battle:
    battle = db.battles.get_by_primary_key(battle_id)
    if battle.winner_id is not None:
        raise ValueError(f'Battle {battle_id} is already finished')

    return process_battle_round(battle, p1_move, p2_move)
