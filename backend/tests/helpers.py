from datetime import UTC, datetime, timedelta

from app.models import LoginSession
from app.security import hash_token

PASSWORD = "sandi-benar"


def login_as(client, db, user):
    """Masuk tanpa memeriksa kata sandi, supaya tes tidak menunggu hash."""
    token = f"token-{user.id}-{datetime.now().timestamp()}"
    db.add(LoginSession(token_hash=hash_token(token), user_id=user.id, expires_at=datetime.now(UTC) + timedelta(days=1)))
    db.commit()
    client.cookies.set("ivs_session", token)
    return token
