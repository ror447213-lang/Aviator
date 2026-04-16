# Aviator Crash Game (FastAPI + SQLite + Vanilla Frontend)

A complete full-stack Aviator-style crash game demo with:

- JWT user authentication
- Wallet system (no demo balance)
- Real-time polling game multiplier
- Bet and cashout flow
- UPI deposit submission via UTR (manual verification only)
- Admin panel for approving/rejecting deposits
- Dark glassmorphism UI

## Project Structure

```
.
├── app/
│   ├── auth.py
│   ├── database.py
│   ├── game_engine.py
│   ├── models.py
│   └── schemas.py
├── frontend/
│   ├── admin.html
│   ├── dashboard.html
│   ├── login.html
│   └── signup.html
├── static/
│   ├── css/style.css
│   └── js/app.js
├── main.py
└── requirements.txt
```

## How to run

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Start server:

```bash
uvicorn main:app --reload
```

3. Open in browser:

- User login: `http://127.0.0.1:8000/login-page`
- Signup: `http://127.0.0.1:8000/signup-page`
- Dashboard: `http://127.0.0.1:8000/dashboard`
- Admin panel: `http://127.0.0.1:8000/admin`

## Notes

- New users start with ₹0 balance.
- Deposits are **never auto-credited**.
- Admin must approve pending UTR submissions.
- Default admin key header value is `admin123` (set `ADMIN_SECRET` in production).

## Future improvements

- WebSocket-based live game stream instead of polling.
- Real payment integration (Razorpay/Paytm) with webhook verification.
- Dedicated admin authentication and role-based access control.
- Cloud deployment with Postgres + Redis + worker queues.
