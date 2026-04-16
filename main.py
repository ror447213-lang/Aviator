from decimal import Decimal
from typing import Annotated
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import Base, engine, get_db
from app.game_engine import AviatorEngine
from app.models import Bet, Deposit, User
from app.schemas import (
    BalanceResponse,
    BetRequest,
    DepositRequest,
    LoginRequest,
    SignupRequest,
    TokenResponse,
)

app = FastAPI(title="Aviator Crash Game API")
app.mount("/static", StaticFiles(directory="static"), name="static")

Base.metadata.create_all(bind=engine)
engine_state = AviatorEngine()
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "admin123")


@app.get("/")
def root():
    return RedirectResponse(url="/login-page")


@app.get("/login-page")
def login_page():
    return FileResponse("frontend/login.html")


@app.get("/signup-page")
def signup_page():
    return FileResponse("frontend/signup.html")


@app.get("/dashboard")
def dashboard_page():
    return FileResponse("frontend/dashboard.html")


@app.get("/admin")
def admin_page():
    return FileResponse("frontend/admin.html")


@app.post("/signup", response_model=TokenResponse)
def signup(payload: SignupRequest, db: Annotated[Session, Depends(get_db)]):
    exists = db.query(User).filter(User.username == payload.username).first()
    if exists:
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(username=payload.username, password=hash_password(payload.password), balance=0)
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id))


@app.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id))


@app.get("/balance", response_model=BalanceResponse)
def balance(current_user: Annotated[User, Depends(get_current_user)]):
    return BalanceResponse(username=current_user.username, balance=float(current_user.balance))


@app.get("/game")
def game_state(db: Annotated[Session, Depends(get_db)]):
    state = engine_state.get_state()
    if state["crashed"]:
        active_bets = db.query(Bet).filter(Bet.round_id == state["round_id"], Bet.status == "active").all()
        for bet in active_bets:
            bet.status = "lost"
        db.commit()
    return state


@app.post("/bet")
def place_bet(
    payload: BetRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    state = engine_state.get_state()
    if state["crashed"]:
        raise HTTPException(status_code=400, detail="Cannot place bet during crash state")

    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Bet amount must be positive")

    if Decimal(str(payload.amount)) > current_user.balance:
        raise HTTPException(status_code=400, detail="Insufficient balance")

    existing = (
        db.query(Bet)
        .filter(Bet.user_id == current_user.id, Bet.round_id == state["round_id"], Bet.status == "active")
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Active bet already exists for this round")

    current_user.balance -= Decimal(str(payload.amount))
    bet = Bet(user_id=current_user.id, round_id=state["round_id"], amount=payload.amount, status="active")
    db.add(bet)
    db.commit()

    return {"message": "Bet placed", "round_id": state["round_id"], "balance": float(current_user.balance)}


@app.post("/cashout")
def cashout(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    state = engine_state.get_state()
    if state["crashed"]:
        raise HTTPException(status_code=400, detail="Round already crashed")

    bet = (
        db.query(Bet)
        .filter(Bet.user_id == current_user.id, Bet.round_id == state["round_id"], Bet.status == "active")
        .first()
    )
    if not bet:
        raise HTTPException(status_code=404, detail="No active bet for current round")

    multiplier = Decimal(str(state["multiplier"]))
    payout = Decimal(str(bet.amount)) * multiplier

    bet.status = "cashed_out"
    bet.cashout_multiplier = float(multiplier)
    bet.payout = payout.quantize(Decimal("0.01"))
    current_user.balance += bet.payout
    db.commit()

    return {
        "message": "Cashed out successfully",
        "multiplier": float(multiplier),
        "payout": float(bet.payout),
        "balance": float(current_user.balance),
    }


@app.post("/deposit/submit")
def submit_deposit(
    payload: DepositRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if payload.amount < 50:
        raise HTTPException(status_code=400, detail="Minimum deposit is ₹50")

    duplicate = db.query(Deposit).filter(Deposit.utr == payload.utr).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="UTR already submitted")

    deposit = Deposit(user_id=current_user.id, amount=payload.amount, utr=payload.utr, status="pending")
    db.add(deposit)
    db.commit()
    return {"message": "Deposit submitted for manual verification", "status": "pending"}


@app.get("/history")
def history(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    deposits = (
        db.query(Deposit)
        .filter(Deposit.user_id == current_user.id)
        .order_by(Deposit.id.desc())
        .limit(20)
        .all()
    )
    bets = db.query(Bet).filter(Bet.user_id == current_user.id).order_by(Bet.id.desc()).limit(20).all()
    return {
        "deposits": [
            {"amount": float(d.amount), "utr": d.utr, "status": d.status, "created_at": d.created_at.isoformat()}
            for d in deposits
        ],
        "bets": [
            {
                "amount": float(b.amount),
                "status": b.status,
                "round_id": b.round_id,
                "cashout_multiplier": b.cashout_multiplier,
                "payout": float(b.payout) if b.payout else None,
                "created_at": b.created_at.isoformat(),
            }
            for b in bets
        ],
    }


def verify_admin(request: Request):
    key = request.headers.get("x-admin-key")
    if key != ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Invalid admin key")


@app.get("/admin/deposits")
def admin_deposits(request: Request, db: Annotated[Session, Depends(get_db)]):
    verify_admin(request)
    rows = db.query(Deposit, User).join(User, User.id == Deposit.user_id).order_by(Deposit.id.desc()).all()
    return [
        {
            "id": d.id,
            "username": u.username,
            "amount": float(d.amount),
            "utr": d.utr,
            "status": d.status,
            "created_at": d.created_at.isoformat(),
        }
        for d, u in rows
    ]


@app.post("/admin/approve/{deposit_id}")
def approve_deposit(deposit_id: int, request: Request, db: Annotated[Session, Depends(get_db)]):
    verify_admin(request)
    deposit = db.query(Deposit).filter(Deposit.id == deposit_id).first()
    if not deposit:
        raise HTTPException(status_code=404, detail="Deposit not found")
    if deposit.status != "pending":
        raise HTTPException(status_code=400, detail="Deposit already processed")

    user = db.query(User).filter(User.id == deposit.user_id).first()
    deposit.status = "approved"
    user.balance += Decimal(str(deposit.amount))
    db.commit()
    return {"message": "Deposit approved and wallet credited"}


@app.post("/admin/reject/{deposit_id}")
def reject_deposit(deposit_id: int, request: Request, db: Annotated[Session, Depends(get_db)]):
    verify_admin(request)
    deposit = db.query(Deposit).filter(Deposit.id == deposit_id).first()
    if not deposit:
        raise HTTPException(status_code=404, detail="Deposit not found")
    if deposit.status != "pending":
        raise HTTPException(status_code=400, detail="Deposit already processed")

    deposit.status = "rejected"
    db.commit()
    return {"message": "Deposit rejected"}
