"""Đăng ký, đăng nhập, phiên làm việc."""

import hashlib
import secrets
from functools import lru_cache
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

from app.db.session import Row
from app.repositories import accounts as repo

SESSION_DAYS = 14
LOGIN_LIMIT, LOGIN_MINUTES = 5, 15  # mỗi email
IP_LIMIT, IP_MINUTES = 50, 15  # mỗi địa chỉ, tính chung đăng nhập và đăng ký

_hasher = PasswordHasher()


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(16))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _limit(key: str, limit: int, minutes: int) -> None:
    if not repo.record_attempt(key, limit, minutes):
        raise HTTPException(429, f"Thử quá nhiều lần. Đợi {minutes} phút rồi thử lại.")


def _matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def _open_session(user_id: int) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    return {"token": token, "expires_at": repo.create_session(_digest(token), user_id, SESSION_DAYS)}


def register(email: str, password: str, policy_version: str, ip: str) -> dict[str, Any]:
    _limit(f"ip:{ip}", IP_LIMIT, IP_MINUTES)
    user = repo.create_user(email, _hasher.hash(password), policy_version)
    if not user:
        raise HTTPException(
            409, "Không tạo được tài khoản với thông tin này. Nếu đã từng đăng ký, hãy đăng nhập."
        )
    return _open_session(user["id"])


def login(email: str, password: str, ip: str) -> dict[str, Any]:
    _limit(f"ip:{ip}", IP_LIMIT, IP_MINUTES)
    _limit(f"login:{email}", LOGIN_LIMIT, LOGIN_MINUTES)
    user = repo.find_user(email)
    # Email không tồn tại vẫn tính băm, để thời gian trả lời không cho biết email có tài khoản hay không
    ok = _matches(user["password_hash"] if user else _dummy_hash(), password)
    if not user or not ok:
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
    repo.clear_attempts(f"login:{email}")
    return _open_session(user["id"])


def logout(token: str) -> None:
    if token:
        repo.delete_session(_digest(token))


def _confirmed(token: str, password: str) -> Row:
    """Người đang đăng nhập, sau khi nhập lại đúng mật khẩu. Dùng chung bộ đếm với đăng nhập."""
    user = user_of(token)
    if not user:
        raise HTTPException(401, "Phiên đã hết hạn. Đăng nhập lại.")
    _limit(f"login:{user['email']}", LOGIN_LIMIT, LOGIN_MINUTES)
    saved = repo.find_user(user["email"])
    if not saved or not _matches(saved["password_hash"], password):
        raise HTTPException(400, "Mật khẩu hiện tại không đúng.")
    repo.clear_attempts(f"login:{user['email']}")
    return user


def change_password(token: str, password: str, new_password: str) -> None:
    user = _confirmed(token, password)
    repo.set_password(user["id"], _hasher.hash(new_password), _digest(token))


def delete(token: str, password: str) -> None:
    user = _confirmed(token, password)
    repo.delete_user(user["id"], [f"login:{user['email']}", f"pay:{user['id']}"])


def user_of(token: str) -> Row | None:
    return repo.session_user(_digest(token)) if token else None
