from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.schemas.game import GameCreate, SequenceCheck
from database import get_db
from app.models.game import Game
from rules import MAX_QUERIES, Game as RuleGame
from app.schemas.game import CodeSubmission
from rules import score as calculate_score

router = APIRouter()

SEED = 1234
@router.post("/")
def create_game(game_data: GameCreate, db: Session = Depends(get_db)):

    rule_game = RuleGame(seed=SEED, tier=game_data.tier)
    new_game = Game(
        user_id="test_user",
        seed=SEED,
        tier=game_data.tier
    )


    db.add(new_game)
    db.commit()
    db.refresh(new_game)

    return {
        "message": "Game created successfully",
        "game_id": new_game.id,
        "status": new_game.status
    }


@router.get("/{game_id}")
def get_game(game_id: int, db: Session = Depends(get_db)):

    game = db.query(Game).filter(Game.id == game_id).first()

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found"
        )

    return {
        "game_id": game.id,
        "user_id": game.user_id,
        "tier": game.tier,
        "queries_used": game.queries_used,
        "status": game.status
    }
@router.post("/{game_id}/query")
def game_query(
    game_id: int,
    query: SequenceCheck,
    db: Session = Depends(get_db),
):
 game = db.query(Game).filter(Game.id == game_id).first()
 if game is None:
     raise HTTPException(
         status_code=404,
         detail="Game not found"
     )
 if game.status != "active":
     raise HTTPException(
         status_code=400,
         detail="Game is not active"
     )
 if game.queries_used >= MAX_QUERIES:
     raise HTTPException(
         status_code=400,
         detail="Maximum number of queries reached"
     )
 created_game_instance = RuleGame(
     seed=SEED, 
     tier=int(game.tier))
 try:
    result = created_game_instance.query(query.sequence)
 except ValueError as error:
     raise HTTPException(
         status_code=422,
         detail=str(error)
    )
 game.queries_used += 1
 db.commit()
 db.refresh(game)

 return{
     "game_id": game.id,
     "sequence": query.sequence,
     "result": result,
     "queries_used": game.queries_used,
     "remaining_queries": MAX_QUERIES - game.queries_used
 }
 @router.post("/{game_id}/submit")
 def submit_code(
         game_id: int,
         submission:CodeSubmission,
         db: Session = Depends(get_db)
): 
     game = db.query(Game).filter(Game.id == game_id).first()
     if game is None:
         raise HTTPException(
         status_code=404,
            detail="Game not found"
        )
     if game.status != "active":
        raise HTTPException(
            status_code=400,
            detail="Game is not active"
        )

     try: 
        final_score = calculate_score(
            submission.code,
            seed=game.seed,
            tier=int(game.tier)
        )
     except Exception:
        raise HTTPException(
            status_code = 400,
            detail = "Unable to evaluate submitted cod" \
            
        )
     game.score = float(final_score)
     game.status = "completed"

     db.commit()
     db.refresh(game)

     return {
        "message": "Code submitted successfully",
        "game_id": game.id,
        "score": game.score,
        "percentage": round(game.score * 100, 2),
        "status": game.status
    }

    