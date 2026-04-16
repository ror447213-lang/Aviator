from pydantic import BaseModel, Field, constr


class SignupRequest(BaseModel):
    username: constr(strip_whitespace=True, min_length=3, max_length=50)
    password: constr(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class BalanceResponse(BaseModel):
    username: str
    balance: float


class BetRequest(BaseModel):
    amount: float = Field(..., ge=1)


class DepositRequest(BaseModel):
    amount: float = Field(..., ge=50)
    utr: constr(strip_whitespace=True, min_length=8, max_length=64)
