"""Tài khoản, phiên và quyền theo gói, gọi thẳng API như người dùng bỏ qua giao diện."""

import uuid

import psycopg
import pytest

from app.core.config import get_settings
from app.repositories import accounts as repo
from tests.seed import TEST_PASSWORD, registration

pytestmark = pytest.mark.db
SITE = {"ward": "00166", "category": "cafe", "radius_m": 400}


@pytest.fixture(autouse=True)
def enforced(client, db_url, monkeypatch):
    monkeypatch.setattr(get_settings(), "plans_enforced", True)
    with psycopg.connect(db_url) as conn:
        conn.execute("DELETE FROM auth_attempts")
        conn.execute("DELETE FROM feature_usage")


@pytest.fixture
def stub(monkeypatch):
    from app.api.v1.endpoints import recommendations

    monkeypatch.setattr(recommendations, "recommend", lambda body: {"ok": True})


def new_email() -> str:
    return f"{uuid.uuid4().hex}@example.test"


def auth(client, email: str) -> dict[str, str]:
    r = client.post("/api/v1/account/login", json={"email": email, "password": TEST_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_register_login_logout(client, db_url):
    email = new_email()
    body = registration(f"  {email.upper()} ")
    r = client.post("/api/v1/account/register", json=body)
    assert r.status_code == 201
    token = r.json()["token"]
    head = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/account/access", headers=head).json()
    assert me["user"]["email"] == email and me["plan"] == "free"
    with psycopg.connect(db_url) as conn:
        saved = conn.execute("SELECT password_hash FROM users WHERE email=%s", (email,)).fetchone()
        assert saved and saved[0].startswith("$argon2id$")
        assert not conn.execute("SELECT 1 FROM user_sessions WHERE token_hash=%s", (token,)).fetchone()
    assert client.post("/api/v1/account/register", json=body).status_code == 409
    assert client.post("/api/v1/account/logout", headers=head).status_code == 204
    assert client.get("/api/v1/account/access", headers=head).json()["user"] is None
    assert auth(client, email)


@pytest.mark.parametrize(
    "change",
    [
        {"email": "khong-phai-email"},
        {"password": "ngan"},
        {"consent": False},
        {"consent": None},
        {"terms": False},
        {"policy_version": "moi"},
    ],
)
def test_register_rejects_bad_input(client, change):
    body = registration(new_email()) | change
    assert client.post("/api/v1/account/register", json=body).status_code == 422


def test_login_error_does_not_reveal_accounts(client):
    replies = [
        client.post("/api/v1/account/login", json={"email": e, "password": "sai-mat-khau"})
        for e in ("free@example.test", new_email())
    ]
    assert [r.status_code for r in replies] == [401, 401]
    assert replies[0].json() == replies[1].json()


def test_login_attempts_are_limited(client):
    email = new_email()
    body = {"email": email, "password": "sai-mat-khau"}
    codes = [client.post("/api/v1/account/login", json=body).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    # Khóa theo email, không khóa người khác cùng mạng; đăng nhập đúng thì xóa bộ đếm
    for _ in range(2):
        for _ in range(4):
            client.post("/api/v1/account/login", json={**body, "email": "free@example.test"})
        assert auth(client, "free@example.test")


def test_expired_session_is_rejected(client, db_url):
    head = auth(client, "free@example.test")
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE user_sessions SET expires_at = now() - interval '1 minute'")
    assert client.get("/api/v1/account/access", headers=head).json()["user"] is None


PRO_CALLS = [
    ("POST", "/scoring/rank", {"weights": {"competition": 0}}),
    ("POST", "/scoring/screen", {}),
    ("GET", "/scoring/secondary.csv", None),
    ("POST", "/studio/sites", {"locations": []}),
    ("POST", "/studio/report", {"format": "pdf"}),
    ("GET", "/coffee/report.pdf", None),
]


@pytest.mark.parametrize(("method", "path", "body"), PRO_CALLS)
def test_paid_features_need_pro(client, method, path, body):
    def call(head):
        return client.request(method, "/api/v1" + path, json=body, headers=head)

    anon, free = call({}), call(auth(client, "free@example.test"))
    if path in ("/studio/sites", "/studio/report", "/scoring/screen") and anon.status_code == 422:
        pytest.fail("Kiểm tra quyền phải chạy trước kiểm tra dữ liệu")
    assert anon.status_code == 401 and anon.json()["detail"]["code"] == "login_required"
    assert free.status_code == 403 and free.json()["detail"]["code"] == "upgrade_required"
    # Không có gói dữ liệu cà phê thì 503, thân yêu cầu rỗng thì 422: quan trọng là đã qua bước kiểm tra quyền
    assert call(auth(client, "pro@example.test")).status_code in (200, 422, 503)


def test_pro_gets_weights_and_default_ranking_is_open(client):
    url = "/api/v1/scoring/rank"
    assert client.post(url, json={"weights": {}}).status_code == 200
    r = client.post(url, json={"weights": {"competition": 0}}, headers=auth(client, "pro@example.test"))
    assert r.status_code == 200 and r.json()["weights"]["competition"] == 0


def test_free_daily_quota(client, stub):
    url = "/api/v1/market/recommendations"
    assert client.post(url, json=SITE).status_code == 401
    free = auth(client, "free@example.test")
    replies = [client.post(url, json=SITE, headers=free) for _ in range(6)]
    assert [r.status_code for r in replies] == [200] * 5 + [403]
    assert replies[-1].json()["detail"]["code"] == "quota_exceeded"
    assert client.get("/api/v1/account/access", headers=free).json()["site_tools"] == {"used": 5, "limit": 5}
    # Vùng phục vụ dùng chung hạn mức
    zone = client.post("/api/v1/market/isochrones", json={"lng": 105.79, "lat": 21.03}, headers=free)
    assert zone.status_code == 403
    pro = auth(client, "pro@example.test")
    assert all(client.post(url, json=SITE, headers=pro).status_code == 200 for _ in range(7))


def test_failed_analysis_returns_the_use(client):
    free = auth(client, "free@example.test")
    r = client.post("/api/v1/market/recommendations", json={**SITE, "ward": "99999"}, headers=free)
    assert r.status_code == 404
    assert client.get("/api/v1/account/access", headers=free).json()["site_tools"]["used"] == 0


def test_subscription_expiry_and_renewal(client, db_url):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    user = repo.find_user(email)
    assert user
    first = repo.add_subscription(user["id"], "pro", 30, "grant")
    second = repo.add_subscription(user["id"], "pro", 30, "grant")
    assert second["starts_at"] == first["ends_at"]
    me = client.get("/api/v1/account/access", headers=auth(client, email)).json()
    assert me["plan"] == "pro" and me["ends_at"][:10] == second["ends_at"].date().isoformat()
    assert len(me["periods"]) == 2
    with psycopg.connect(db_url) as conn:
        conn.execute(
            """UPDATE subscriptions SET starts_at = starts_at - interval '90 days',
               ends_at = ends_at - interval '90 days' WHERE user_id=%s""",
            (user["id"],),
        )
    assert client.get("/api/v1/account/access", headers=auth(client, email)).json()["plan"] == "free"


def test_everything_open_when_not_enforced(client, monkeypatch, stub):
    monkeypatch.setattr(get_settings(), "plans_enforced", False)
    assert client.post("/api/v1/market/recommendations", json=SITE).status_code == 200
    me = client.get("/api/v1/account/access").json()
    assert me["enforced"] is False and "export" in me["features"] and me["site_tools"]["limit"] is None


def test_plan_table(client):
    d = client.get("/api/v1/plans").json()
    assert [p["id"] for p in d["plans"]] == ["free", "pro", "business"]
    assert [p["price_vnd"] for p in d["plans"]] == [0, 149_000, None]
    assert "chưa kiểm chứng" in d["price_note"]


def test_consent_keeps_policy_version(client, db_url):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    with psycopg.connect(db_url) as conn:
        row = conn.execute(
            "SELECT policy_version, consent_at IS NOT NULL FROM users WHERE email=%s", (email,)
        ).fetchone()
    assert row == ("2026-12-27", True)


def test_change_password_signs_out_other_devices(client):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    here, other = auth(client, email), auth(client, email)
    body = {"password": TEST_PASSWORD, "new_password": "mat-khau-moi-hon"}
    url = "/api/v1/account/password"
    assert client.post(url, json=body).status_code == 401
    assert client.post(url, json=body | {"password": "sai"}, headers=here).status_code == 400
    assert client.post(url, json=body | {"new_password": "ngan"}, headers=here).status_code == 422
    assert client.post(url, json=body, headers=here).status_code == 204
    assert client.get("/api/v1/account/access", headers=here).json()["user"]
    assert client.get("/api/v1/account/access", headers=other).json()["user"] is None
    old = client.post("/api/v1/account/login", json={"email": email, "password": TEST_PASSWORD})
    assert old.status_code == 401


def test_delete_account_leaves_nothing(client, db_url):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    head = auth(client, email)
    with psycopg.connect(db_url) as conn:
        uid = conn.execute("SELECT id FROM users WHERE email=%s", (email,)).fetchone()[0]
        others = conn.execute("SELECT count(*) FROM users").fetchone()[0] - 1
        conn.execute(
            "INSERT INTO feature_usage(user_id, feature, day, used) VALUES (%s, 'site_tools', now(), 1)",
            (uid,),
        )
        conn.execute(
            """INSERT INTO payments(ref, user_id, plan, days, amount_vnd, expires_at)
               VALUES (%s, %s, 'pro', 30, 1000, now())""",
            (uuid.uuid4().hex, uid),
        )
    repo.add_subscription(uid, "pro", 30, "grant")
    content = {"kind": "grid", "cell": "CG-12", "school": 400, "max_other": None}
    saved = client.post("/api/v1/projects", json={"name": "Thử", "content": content}, headers=head)
    assert saved.status_code == 201, saved.text

    url = "/api/v1/account/delete"
    assert client.post(url, json={"password": "sai"}, headers=head).status_code == 400
    assert client.post(url, json={"password": TEST_PASSWORD}, headers=head).status_code == 204
    with psycopg.connect(db_url) as conn:
        for table in ("user_sessions", "subscriptions", "feature_usage", "payments", "projects"):
            assert not conn.execute(f"SELECT 1 FROM {table} WHERE user_id=%s", (uid,)).fetchone(), table
        assert not conn.execute("SELECT 1 FROM auth_attempts WHERE key LIKE %s", (f"%{email}",)).fetchone()
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == others
    assert client.get("/api/v1/account/access", headers=head).json()["user"] is None


def test_wrong_passwords_on_account_page_are_limited(client):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    head = auth(client, email)
    url = "/api/v1/account/delete"
    codes = [client.post(url, json={"password": "sai"}, headers=head).status_code for _ in range(6)]
    assert codes == [400] * 5 + [429]
