"""
test_admin.py — Tests for admin endpoints.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.auth import create_access_token, hash_password, verify_password
from backend.app.database import get_db
from backend.app.main import app
from backend.tests.conftest import make_client
from backend.app.models import (
    Class, ClassStudent, Lab, Message, SenderType,
    Session, SystemConfig, UsageStat, User, UserRole,
)
from tests.conftest import make_user


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def seed_users(db_session: AsyncSession) -> dict[str, User]:
    admin = make_user(role=UserRole.admin, username="admin1")
    teacher = make_user(role=UserRole.teacher, username="teacher1")
    student_a = make_user(role=UserRole.student, username="student_a")
    student_b = make_user(role=UserRole.student, username="student_b")
    deleted = make_user(role=UserRole.student, username="deleted_s", is_deleted=True)
    db_session.add_all([admin, teacher, student_a, student_b, deleted])
    await db_session.commit()
    for u in [admin, teacher, student_a, student_b, deleted]:
        await db_session.refresh(u)
    return {"admin": admin, "teacher": teacher, "student_a": student_a,
            "student_b": student_b, "deleted": deleted}


@pytest_asyncio.fixture
async def seed_full(db_session: AsyncSession) -> dict:
    admin = make_user(role=UserRole.admin, username="admin1")
    teacher = make_user(role=UserRole.teacher, username="teacher1")
    teacher2 = make_user(role=UserRole.teacher, username="teacher2")
    student_a = make_user(role=UserRole.student, username="student_a")
    student_b = make_user(role=UserRole.student, username="student_b")
    db_session.add_all([admin, teacher, teacher2, student_a, student_b])
    await db_session.flush()

    cls = Class(name="Admin Test Class", teacher_id=teacher.id, invite_code="ADM001")
    db_session.add(cls)
    await db_session.flush()
    lab = Lab(class_id=cls.id, name="Admin Test Lab")
    db_session.add(lab)
    await db_session.flush()
    deleted_cls = Class(name="Deleted Class", teacher_id=teacher.id,
                        invite_code="DEL001", is_deleted=True)
    db_session.add(deleted_cls)
    await db_session.flush()
    deleted_lab = Lab(class_id=cls.id, name="Deleted Lab", is_deleted=True)
    db_session.add(deleted_lab)
    await db_session.flush()

    db_session.add_all([
        ClassStudent(class_id=cls.id, student_id=student_a.id),
        ClassStudent(class_id=cls.id, student_id=student_b.id),
    ])
    await db_session.flush()

    sess = Session(user_id=student_a.id, lab_id=lab.id, title="Test Session")
    db_session.add(sess)
    await db_session.flush()
    m1 = Message(session_id=sess.id, sender=SenderType.user, content="Hello", total_tokens=10)
    m2 = Message(session_id=sess.id, sender=SenderType.llm, content="Hi!", total_tokens=15)
    db_session.add_all([m1, m2])

    old_sess = Session(user_id=student_a.id, lab_id=lab.id, title="Old Session")
    db_session.add(old_sess)
    await db_session.flush()
    old_sess.created_at = datetime.now(timezone.utc) - timedelta(days=100)
    db_session.add(old_sess)
    old_msg = Message(session_id=old_sess.id, sender=SenderType.user,
                      content="Old message", total_tokens=5)
    db_session.add(old_msg)

    usage = UsageStat(user_id=student_a.id, date=date.today(),
                      tokens_used=1234, request_count=5)
    db_session.add(usage)
    await db_session.commit()
    for obj in [admin, teacher, teacher2, student_a, student_b, cls, lab,
                sess, old_sess, deleted_cls, deleted_lab]:
        await db_session.refresh(obj)
    return {
        "admin": admin, "teacher": teacher, "teacher2": teacher2,
        "student_a": student_a, "student_b": student_b,
        "class": cls, "lab": lab, "session": sess,
        "old_session": old_sess, "deleted_class": deleted_cls,
        "deleted_lab": deleted_lab,
    }


@pytest_asyncio.fixture
async def admin_client(db_session, seed_users):
    async def override():
        yield db_session
    app.dependency_overrides[get_db] = override
    token = create_access_token(user_id=seed_users["admin"].id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_full_client(db_session, seed_full):
    async def override():
        yield db_session
    app.dependency_overrides[get_db] = override
    token = create_access_token(user_id=seed_full["admin"].id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def student_client(db_session, seed_users):
    async def override():
        yield db_session
    app.dependency_overrides[get_db] = override
    token = create_access_token(user_id=seed_users["student_a"].id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def student_full_client(db_session, seed_full):
    async def override():
        yield db_session
    app.dependency_overrides[get_db] = override
    token = create_access_token(user_id=seed_full["student_a"].id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"Authorization": f"Bearer {token}"}) as c:
        yield c
    app.dependency_overrides.clear()


# ===================================================================
# Original endpoints
# ===================================================================

class TestListUsers:
    async def test_admin_gets_non_deleted_users(self, admin_client, seed_users):
        resp = await admin_client.get("/api/admin/users")
        assert resp.status_code == 200
        usernames = [u["username"] for u in resp.json()]
        assert "deleted_s" not in usernames
        assert len(resp.json()) == 4

    async def test_student_rejected_403(self, student_client):
        resp = await student_client.get("/api/admin/users")
        assert resp.status_code == 403

    async def test_unauthenticated_401(self, db_session):
        async def override():
            yield db_session
        app.dependency_overrides[get_db] = override
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.get("/api/admin/users")
        app.dependency_overrides.clear()
        assert resp.status_code == 401


class TestCreateUser:
    async def test_admin_creates_user(self, admin_client):
        resp = await admin_client.post("/api/admin/users", json={
            "username": "new_user", "password": "securePass1",
            "role": "student", "daily_token_quota": 30_000,
        })
        assert resp.status_code == 201
        assert resp.json()["username"] == "new_user"

    async def test_duplicate_username_409(self, admin_client, seed_users):
        resp = await admin_client.post("/api/admin/users", json={
            "username": "student_a", "password": "securePass1",
        })
        assert resp.status_code == 409

    async def test_student_cannot_create_403(self, student_client):
        resp = await student_client.post("/api/admin/users", json={
            "username": "hacker", "password": "securePass1",
        })
        assert resp.status_code == 403


class TestUpdateQuota:
    async def test_admin_updates_quota(self, admin_client, seed_users):
        resp = await admin_client.put(
            f"/api/admin/users/{seed_users['student_a'].id}/quota",
            json={"daily_token_quota": 10_000},
        )
        assert resp.status_code == 200
        assert resp.json()["daily_token_quota"] == 10_000

    async def test_nonexistent_user_404(self, admin_client):
        resp = await admin_client.put(
            f"/api/admin/users/{uuid.uuid4()}/quota",
            json={"daily_token_quota": 100},
        )
        assert resp.status_code == 404

    async def test_weekly_quota_is_kept_unless_given(self, admin_client, seed_users):
        url = f"/api/admin/users/{seed_users['student_a'].id}/quota"
        both = await admin_client.put(url, json={"daily_token_quota": 7, "weekly_token_quota": 30})
        daily_only = await admin_client.put(url, json={"daily_token_quota": 8})
        assert (both.json()["daily_token_quota"], both.json()["weekly_token_quota"]) == (7, 30)
        assert (daily_only.json()["daily_token_quota"], daily_only.json()["weekly_token_quota"]) == (8, 30)

    async def test_admin_resets_any_user_and_keeps_usage(self, admin_client, seed_users, db_session):
        from backend.app.models import UsageStat
        from backend.app.services import quota_service
        student = seed_users['student_a']
        db_session.add(UsageStat(user_id=student.id, date=quota_service.today(), tokens_used=student.daily_token_quota))
        await db_session.commit()
        resp = await admin_client.post(f"/api/admin/users/{student.id}/quota-refill")
        assert resp.status_code == 200
        body = resp.json()
        assert body["used"] == student.daily_token_quota and body["limit"] == 2 * student.daily_token_quota
        assert body["week_limit"] == student.weekly_token_quota + student.daily_token_quota

    async def test_student_cannot_reset_403(self, student_client, seed_users):
        resp = await student_client.post(f"/api/admin/users/{seed_users['student_a'].id}/quota-refill")
        assert resp.status_code == 403

    async def test_negative_quota_422(self, admin_client, seed_users):
        resp = await admin_client.put(
            f"/api/admin/users/{seed_users['student_a'].id}/quota",
            json={"daily_token_quota": -5},
        )
        assert resp.status_code == 422


class TestUpdateRole:
    async def test_admin_changes_role(self, admin_client, seed_users):
        resp = await admin_client.put(
            f"/api/admin/users/{seed_users['student_a'].id}/role",
            json={"role": "teacher"},
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "teacher"

    async def test_nonexistent_user_404(self, admin_client):
        resp = await admin_client.put(
            f"/api/admin/users/{uuid.uuid4()}/role", json={"role": "teacher"},
        )
        assert resp.status_code == 404

    async def test_student_cannot_change_role_403(self, student_client, seed_users):
        resp = await student_client.put(
            f"/api/admin/users/{seed_users['student_b'].id}/role",
            json={"role": "admin"},
        )
        assert resp.status_code == 403


class TestDeleteUser:
    async def test_admin_soft_deletes(self, admin_client, seed_users, db_session):
        student = seed_users["student_a"]
        resp = await admin_client.delete(f"/api/admin/users/{student.id}")
        assert resp.status_code == 204
        await db_session.refresh(student)
        assert student.is_deleted is True

    async def test_already_deleted_404(self, admin_client, seed_users):
        resp = await admin_client.delete(f"/api/admin/users/{seed_users['deleted'].id}")
        assert resp.status_code == 404

    async def test_admin_cannot_delete_self_nor_change_own_role(self, admin_client, seed_users, db_session):
        admin = seed_users["admin"]
        resp = await admin_client.delete(f"/api/admin/users/{admin.id}")
        assert resp.status_code == 400 and resp.json()["detail"] == "cannot_delete_self"
        resp = await admin_client.put(f"/api/admin/users/{admin.id}/role", json={"role": "teacher"})
        assert resp.status_code == 400 and resp.json()["detail"] == "cannot_change_own_role"
        assert (await admin_client.put(f"/api/admin/users/{admin.id}/role", json={"role": "admin"})).status_code == 200
        await db_session.refresh(admin)
        assert admin.role == UserRole.admin and not admin.is_deleted

    async def test_another_admin_can_be_removed_while_one_stays(self, admin_client, seed_users):
        other = seed_users["teacher"]
        assert (await admin_client.put(f"/api/admin/users/{other.id}/role", json={"role": "admin"})).status_code == 200
        assert (await admin_client.delete(f"/api/admin/users/{other.id}")).status_code == 204

    async def test_student_cannot_delete_403(self, student_client, seed_users):
        resp = await student_client.delete(f"/api/admin/users/{seed_users['student_b'].id}")
        assert resp.status_code == 403


class TestLLMConfig:
    async def test_admin_upserts_llm_config(self, admin_client):
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://newhost:11434/v1", "api_key": "new-key", "model": "llama3",
        })
        assert resp.status_code == 200
        assert resp.json()["model"] == "llama3"

    async def test_admin_reads_llm_config(self, admin_client):
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://test:1234/v1", "api_key": "key123", "model": "qwen",
        })
        resp = await admin_client.get("/api/admin/llm/config")
        assert resp.status_code == 200
        assert resp.json()["model"] == "qwen"

    async def test_upsert_overwrites(self, admin_client):
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://first/v1", "api_key": "k1", "model": "m1",
        })
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://second/v1", "api_key": "k2", "model": "m2",
        })
        resp = await admin_client.get("/api/admin/llm/config")
        assert resp.json()["model"] == "m2"

    async def test_student_cannot_upsert_403(self, student_client):
        resp = await student_client.put("/api/admin/llm/config", json={
            "base_url": "http://x", "api_key": "x", "model": "x",
        })
        assert resp.status_code == 403

    async def test_agent_keys_roundtrip(self, admin_client):
        """The agent slot (the research agent's model) is admin-configurable and
        survives a GET after PUT."""
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m",
            "agent_base_url": "http://big/v1",
            "agent_api_key": "big-key",
            "agent_model": "qwen3-235b",
        })
        assert resp.status_code == 200

        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["agent_model"] == "qwen3-235b"
        assert got["agent_base_url"] == "http://big/v1"

    async def test_agent_fields_default_empty(self, admin_client):
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m",
        })
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["agent_model"] == ""

    async def test_hint_keys_are_rejected(self, admin_client):
        """The hint slot is gone, not aliased — a stale client must not silently
        write a key nothing reads."""
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert not [k for k in got if k.startswith("hint_")]

    async def test_v81_vlm_slot_roundtrip(self, admin_client):
        """The VLM slot (garbled-formula transcription, off-peak worker;
        empty = feature off) is admin-configurable and survives a GET after PUT."""
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m",
            "vlm_base_url": "http://vision/v1",
            "vlm_api_key": "v-key",
            "vlm_model": "qwen3.5-122b-a10b",
        })
        assert resp.status_code == 200
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["vlm_model"] == "qwen3.5-122b-a10b"
        assert got["vlm_base_url"] == "http://vision/v1"

    async def test_history_context_percent_roundtrip(self, admin_client):
        """The share of the model context the chat history may use is
        admin-configurable (0-70) and survives a GET after PUT."""
        base = {"base_url": "http://main/v1", "api_key": "k", "model": "m"}
        resp = await admin_client.put("/api/admin/llm/config", json={**base, "history_context_percent": "20"})
        assert resp.status_code == 200
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["history_context_percent"] == "20"
        assert got["research_limits"]["history_context_percent"] == {"default": 50, "min": 0, "max": 70}
        resp = await admin_client.put("/api/admin/llm/config", json={**base, "history_context_percent": "71"})
        assert resp.status_code == 422
        assert "context_max_tokens" not in got

    async def test_mineru_server_roundtrip_and_read_only_deployment_info(self, admin_client, monkeypatch):
        monkeypatch.setenv("PDF_MINERU_SERVER_URL", "http://edullm-mineru-vlm:8000/v1")
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["mineru_server_url"] == "" and got["mineru_default_url"] == "http://edullm-mineru-vlm:8000/v1"
        assert "features" not in got            # the feature flags went on 2026-11-26
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m",
            "mineru_server_url": "http://other-mineru:8000/v1"})
        assert resp.status_code == 200 and resp.json()["mineru_server_url"] == "http://other-mineru:8000/v1"
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m", "mineru_api_key": "mk"})
        assert resp.json()["mineru_api_key"] == "mk"
        assert resp.json()["mineru_server_url"] == "http://other-mineru:8000/v1"  # not sent: kept

    async def test_a_save_sends_only_what_changed(self, admin_client):
        """The page sends only changed fields (2026-11-19): the main model
        need not be sent, but it may not be emptied."""
        await admin_client.put("/api/admin/llm/config", json={"base_url": "http://main/v1", "api_key": "k", "model": "m"})
        resp = await admin_client.put("/api/admin/llm/config", json={"rerank_enabled": "off", "history_context_percent": "40"})
        assert resp.status_code == 200, resp.text
        got = resp.json()
        assert (got["rerank_enabled"], got["history_context_percent"], got["model"], got["api_key"]) == ("off", "40", "m", "k")
        assert (await admin_client.put("/api/admin/llm/config", json={"model": ""})).status_code == 422
        assert (await admin_client.put("/api/admin/llm/config", json={"rerank_enabled": "maybe"})).status_code == 422

    async def test_picture_caption_settings_roundtrip_and_check(self, admin_client):
        base = {"base_url": "http://main/v1", "api_key": "k", "model": "m"}
        resp = await admin_client.put("/api/admin/llm/config", json={
            **base, "picture_captions": "on", "picture_caption_priority": "10",
            "picture_caption_budget_seconds": "600"})
        assert resp.status_code == 200
        got = resp.json()
        assert (got["picture_captions"], got["picture_caption_priority"],
                got["picture_caption_budget_seconds"]) == ("on", "10", "600")
        for field, value in (("picture_captions", "yes"), ("picture_caption_priority", "high"),
                             ("picture_caption_budget_seconds", "5")):
            resp = await admin_client.put("/api/admin/llm/config", json={**base, field: value})
            assert resp.status_code == 422, field

    async def test_research_limits_roundtrip_and_range_check(self, admin_client):
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m",
            "agent_max_tool_calls": "20", "agent_total_seconds": "180",
        })
        assert resp.status_code == 200
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["agent_max_tool_calls"] == "20" and got["agent_total_seconds"] == "180"
        assert got["agent_max_visual_calls"] == ""  # default
        for bad in ("0", "81", "eight"):
            resp = await admin_client.put("/api/admin/llm/config", json={
                "base_url": "http://main/v1", "api_key": "k", "model": "m",
                "agent_max_tool_calls": bad,
            })
            assert resp.status_code == 422
        got = (await admin_client.get("/api/admin/llm/config")).json()
        assert got["agent_max_tool_calls"] == "20"
        # The form shows each default and range from the backend.
        assert got["research_limits"]["agent_max_tool_calls"] == {"default": 40, "min": 1, "max": 80}
        assert got["research_limits"]["agent_max_code_calls"] == {"default": 12, "min": 1, "max": 30}
        assert got["research_limits"]["agent_max_input_tokens"]["default"] == 160000
        assert len(got["research_limits"]) == 8 and "tp_context_percent" not in got["research_limits"]
        # An empty value goes back to the default.
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "k", "model": "m", "agent_max_tool_calls": "",
        })
        assert resp.status_code == 200 and resp.json()["agent_max_tool_calls"] == ""

    # --- full model-routing table ---------------------------------

    async def test_admin_sets_and_reads_routing_fields(self, admin_client):
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "mk", "model": "big",
            "embedding_url": "http://embed/v1", "embedding_api_key": "ek",
            "embedding_model": "bge-m3",
            "rerank_url": "http://rerank", "rerank_api_key": "rk",
            "token_alpha": 0.3, "token_beta": 0.8,
        })
        assert resp.status_code == 200
        data = (await admin_client.get("/api/admin/llm/config")).json()
        assert data["embedding_url"] == "http://embed/v1"
        assert data["rerank_api_key"] == "rk"
        assert data["token_alpha"] == 0.3
        assert data["token_beta"] == 0.8

    async def test_legacy_three_field_put_preserves_routing_fields(self, admin_client):
        # Set a routing field, then a legacy 3-field PUT must not wipe it.
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "mk", "model": "big",
            "agent_model": "big-agent",
        })
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "mk", "model": "big2",
        })
        data = (await admin_client.get("/api/admin/llm/config")).json()
        assert data["model"] == "big2"
        assert data["agent_model"] == "big-agent"  # preserved

    async def test_routing_fields_default_empty(self, admin_client):
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "mk", "model": "big",
        })
        data = (await admin_client.get("/api/admin/llm/config")).json()
        assert data["agent_model"] == ""         # empty = inherits main LLM
        assert data["embedding_url"] == ""
        assert data["main_api_key"] == ""        # empty = the shared key

    async def test_main_model_own_key_is_stored_apart_from_the_shared_key(self, admin_client):
        await admin_client.put("/api/admin/llm/config", json={
            "base_url": "http://main/v1", "api_key": "shared", "model": "big",
        })
        resp = await admin_client.put("/api/admin/llm/config", json={
            "base_url": "https://other/v1", "main_api_key": "own",
        })
        assert resp.status_code == 200
        data = (await admin_client.get("/api/admin/llm/config")).json()
        assert (data["base_url"], data["api_key"], data["main_api_key"]) == ("https://other/v1", "shared", "own")

    async def test_chat_servers_list_is_stored_and_left_alone_when_not_sent(self, admin_client):
        servers = [{"id": "new-1", "name": "ILaaS", "url": "https://other/v1", "model": "m", "key": "k"},
                   {"id": "new-2", "name": "Spare", "url": "", "model": "", "key": ""}]
        assert (await admin_client.put("/api/admin/llm/config", json={"chat_servers": servers})).status_code == 200
        assert (await admin_client.put("/api/admin/llm/config", json={"model": "other"})).status_code == 200
        assert (await admin_client.get("/api/admin/llm/config")).json()["chat_servers"] == servers
        twice = [servers[0], servers[0]]
        assert (await admin_client.put("/api/admin/llm/config", json={"chat_servers": twice})).status_code == 422

    async def test_unreadable_chat_servers_value_reads_as_empty(self, admin_client, db_session):
        db_session.add(SystemConfig(key="CHAT_SERVERS", value="not json"))
        await db_session.commit()
        assert (await admin_client.get("/api/admin/llm/config")).json()["chat_servers"] == []


class TestCSVImport:
    def _csv(self, rows):
        return "\n".join(rows).encode("utf-8")

    async def test_dry_run_preview(self, admin_client, seed_users):
        csv = self._csv(["username,password,role", "brand_new,pass1234,student",
                         "student_a,newpass,student"])
        resp = await admin_client.post("/api/admin/users/import?force=false",
                                       files={"file": ("u.csv", csv, "text/csv")})
        assert resp.status_code == 200
        assert resp.json()["to_create"] == 1
        assert resp.json()["forced"] is False

    async def test_force_import(self, admin_client, seed_users):
        csv = self._csv(["username,password,role", "csv_new,p123,student",
                         "student_a,upd,student"])
        resp = await admin_client.post("/api/admin/users/import?force=true",
                                       files={"file": ("u.csv", csv, "text/csv")})
        assert resp.status_code == 200
        assert resp.json()["created"] == 1

    async def test_import_restores_a_deleted_account(self, admin_client, seed_users, db_session):
        csv = self._csv(["username,password,role", "deleted_s,newpass9,teacher"])
        preview = (await admin_client.post("/api/admin/users/import?force=false",
                                           files={"file": ("u.csv", csv, "text/csv")})).json()
        assert (preview["to_create"], preview["to_update"]) == (0, 1)
        resp = await admin_client.post("/api/admin/users/import?force=true",
                                       files={"file": ("u.csv", csv, "text/csv")})
        assert resp.status_code == 200 and resp.json()["updated"] == 1
        user = seed_users["deleted"]
        await db_session.refresh(user)
        assert user.is_deleted is False
        assert verify_password("newpass9", user.hashed_password)
        assert user.role == UserRole.student  # the role column does not change an existing account

    async def test_empty_csv_400(self, admin_client):
        resp = await admin_client.post("/api/admin/users/import",
                                       files={"file": ("e.csv", b"username,password,role\n", "text/csv")})
        assert resp.status_code == 400

    async def test_short_row_is_conflict_not_500(self, admin_client):
        # A row with fewer columns gives DictReader None values; the old
        # code did None.strip() → 500. It must be reported as a per-row conflict.
        csv = self._csv(["username,password,role", "onlyname"])
        resp = await admin_client.post("/api/admin/users/import?force=false",
                                       files={"file": ("u.csv", csv, "text/csv")})
        assert resp.status_code == 200
        assert resp.json()["conflicts"]  # the short row is flagged, not a crash

    async def test_in_file_duplicate_username_force_no_500(self, admin_client):
        # The same new username twice in one file must not double-INSERT
        # and IntegrityError → 500.
        csv = self._csv(["username,password,role",
                         "dupuser,pass1234,student", "dupuser,pass1234,student"])
        resp = await admin_client.post("/api/admin/users/import?force=true",
                                       files={"file": ("u.csv", csv, "text/csv")})
        assert resp.status_code == 200

    async def test_missing_columns_400(self, admin_client):
        resp = await admin_client.post("/api/admin/users/import",
                                       files={"file": ("b.csv", b"name,pass\nfoo,bar\n", "text/csv")})
        assert resp.status_code == 400

    async def test_student_cannot_import_403(self, student_client):
        resp = await student_client.post("/api/admin/users/import",
                                          files={"file": ("u.csv", b"username,password\nfoo,bar\n", "text/csv")})
        assert resp.status_code == 403


# ===================================================================
# New endpoints
# ===================================================================

class TestAdminListClasses:
    async def test_lists_non_deleted(self, admin_full_client, seed_full):
        resp = await admin_full_client.get("/api/admin/classes")
        assert resp.status_code == 200
        names = [c["name"] for c in resp.json()]
        assert "Admin Test Class" in names
        assert "Deleted Class" not in names

    async def test_teacher_and_counts(self, admin_full_client, seed_full):
        resp = await admin_full_client.get("/api/admin/classes")
        row = next(c for c in resp.json() if c["name"] == "Admin Test Class")
        assert row["teacher_username"] == "teacher1"
        assert row["teacher_ok"] is True
        assert row["lab_count"] == 1                  # the deleted lab is not counted
        assert row["student_count"] == 2
        assert row["questions_7d"] == 2          # "Hello" and "Old message"
        assert row["last_active"] is not None

    async def test_deleted_teacher_is_flagged(self, admin_full_client, seed_full, db_session):
        seed_full["teacher"].is_deleted = True
        await db_session.commit()
        resp = await admin_full_client.get("/api/admin/classes")
        row = next(c for c in resp.json() if c["name"] == "Admin Test Class")
        assert row["teacher_username"] == "teacher1"
        assert row["teacher_ok"] is False

    async def test_owner_no_longer_teacher_is_flagged(self, admin_full_client, seed_full, db_session):
        seed_full["teacher"].role = UserRole.student
        await db_session.commit()
        resp = await admin_full_client.get("/api/admin/classes")
        row = next(c for c in resp.json() if c["name"] == "Admin Test Class")
        assert row["teacher_ok"] is False

    async def test_pagination(self, admin_full_client, seed_full):
        resp = await admin_full_client.get("/api/admin/classes?skip=0&limit=1")
        assert resp.status_code == 200
        assert len(resp.json()) <= 1

    async def test_student_rejected_403(self, student_full_client):
        resp = await student_full_client.get("/api/admin/classes")
        assert resp.status_code == 403


class TestAdminListClassStudents:
    """The teacher route, used by an admin on any class."""
    async def test_lists_enrolled(self, admin_full_client, seed_full):
        resp = await admin_full_client.get(
            f"/api/teacher/classes/{seed_full['class'].id}/students")
        assert resp.status_code == 200
        usernames = [s["username"] for s in resp.json()]
        assert "student_a" in usernames
        assert "student_b" in usernames

    async def test_nonexistent_class_404(self, admin_full_client):
        resp = await admin_full_client.get(
            f"/api/teacher/classes/{uuid.uuid4()}/students")
        assert resp.status_code == 404


class TestAdminListLabs:
    async def test_lists_non_deleted(self, admin_full_client, seed_full):
        resp = await admin_full_client.get("/api/admin/labs")
        assert resp.status_code == 200
        names = [l["name"] for l in resp.json()]
        assert "Admin Test Lab" in names
        assert "Deleted Lab" not in names


class TestAdminTransferClass:
    async def test_successful_transfer(self, admin_full_client, seed_full):
        resp = await admin_full_client.put(
            f"/api/admin/classes/{seed_full['class'].id}/transfer",
            json={"teacher_id": str(seed_full["teacher2"].id)},
        )
        assert resp.status_code == 200
        assert resp.json()["teacher_id"] == str(seed_full["teacher2"].id)

    async def test_nonexistent_teacher_404(self, admin_full_client, seed_full):
        resp = await admin_full_client.put(
            f"/api/admin/classes/{seed_full['class'].id}/transfer",
            json={"teacher_id": str(uuid.uuid4())},
        )
        assert resp.status_code == 404

    async def test_transfer_to_student_404(self, admin_full_client, seed_full):
        resp = await admin_full_client.put(
            f"/api/admin/classes/{seed_full['class'].id}/transfer",
            json={"teacher_id": str(seed_full["student_a"].id)},
        )
        assert resp.status_code == 404

    async def test_nonexistent_class_404(self, admin_full_client):
        resp = await admin_full_client.put(
            f"/api/admin/classes/{uuid.uuid4()}/transfer",
            json={"teacher_id": str(uuid.uuid4())},
        )
        assert resp.status_code == 404


class TestAdminAnalytics:
    async def test_returns_stats(self, admin_full_client, seed_full):
        resp = await admin_full_client.get("/api/admin/analytics")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_tokens"] >= 1234
        assert body["total_requests"] >= 5
        assert body["active_users_7d"] == 1
        assert len(body["daily_breakdown"]) >= 1

    async def test_empty_state(self, admin_client):
        resp = await admin_client.get("/api/admin/analytics")
        assert resp.status_code == 200
        assert resp.json()["total_tokens"] == 0


class TestAdminHardDeleteSession:
    async def test_hard_deletes(self, admin_full_client, seed_full, db_session):
        sid = seed_full["session"].id
        resp = await admin_full_client.delete(f"/api/admin/sessions/{sid}")
        assert resp.status_code == 204
        r = await db_session.execute(select(Session).where(Session.id == sid))
        assert r.scalar_one_or_none() is None
        mr = await db_session.execute(select(Message).where(Message.session_id == sid))
        assert len(mr.scalars().all()) == 0

    async def test_nonexistent_404(self, admin_full_client):
        resp = await admin_full_client.delete(f"/api/admin/sessions/{uuid.uuid4()}")
        assert resp.status_code == 404

    async def test_student_rejected_403(self, student_full_client, seed_full):
        resp = await student_full_client.delete(
            f"/api/admin/sessions/{seed_full['session'].id}")
        assert resp.status_code == 403


class TestAdminPrune:
    async def test_prunes_old(self, admin_full_client, seed_full, db_session):
        old_id = seed_full["old_session"].id
        resp = await admin_full_client.post("/api/admin/maintenance/prune",
                                            json={"older_than_days": 30})
        assert resp.status_code == 200
        assert resp.json()["sessions_deleted"] >= 1
        r = await db_session.execute(select(Session).where(Session.id == old_id))
        assert r.scalar_one_or_none() is None

    async def test_preserves_recent(self, admin_full_client, seed_full, db_session):
        recent_id = seed_full["session"].id
        await admin_full_client.post("/api/admin/maintenance/prune",
                                     json={"older_than_days": 30})
        r = await db_session.execute(select(Session).where(Session.id == recent_id))
        assert r.scalar_one_or_none() is not None

    async def test_dry_run_counts_and_deletes_nothing(self, admin_full_client, seed_full, db_session):
        old_id = seed_full["old_session"].id
        resp = await admin_full_client.post("/api/admin/maintenance/prune",
                                            json={"older_than_days": 30, "dry_run": True})
        assert resp.status_code == 200
        body = resp.json()
        assert body["dry_run"] is True and body["sessions_deleted"] >= 1
        r = await db_session.execute(select(Session).where(Session.id == old_id))
        assert r.scalar_one_or_none() is not None

    async def test_nothing_to_prune(self, admin_full_client):
        resp = await admin_full_client.post("/api/admin/maintenance/prune",
                                            json={"older_than_days": 9999})
        assert resp.status_code == 200
        assert resp.json()["sessions_deleted"] == 0

    async def test_invalid_days_422(self, admin_full_client):
        resp = await admin_full_client.post("/api/admin/maintenance/prune",
                                            json={"older_than_days": 0})
        assert resp.status_code == 422

    async def test_student_rejected_403(self, student_full_client):
        resp = await student_full_client.post("/api/admin/maintenance/prune",
                                              json={"older_than_days": 30})
        assert resp.status_code == 403


class TestAdminDeleteClass:
    async def test_admin_force_deletes_class(self, admin_full_client, seed_full, db_session):
        cid = seed_full["class"].id
        resp = await admin_full_client.delete(f"/api/teacher/classes/{cid}")
        assert resp.status_code == 204
        r = await db_session.execute(select(Class).where(Class.id == cid))
        cls = r.scalar_one_or_none()
        assert cls is not None
        assert cls.is_deleted is True

    async def test_already_deleted_404(self, admin_full_client, seed_full):
        cid = seed_full["deleted_class"].id
        resp = await admin_full_client.delete(f"/api/teacher/classes/{cid}")
        assert resp.status_code == 404

    async def test_student_rejected_403(self, student_full_client, seed_full):
        resp = await student_full_client.delete(f"/api/teacher/classes/{seed_full['class'].id}")
        assert resp.status_code == 403


class TestAdminDeleteLab:
    async def test_admin_force_deletes_lab(self, admin_full_client, seed_full, db_session):
        lid = seed_full["lab"].id
        resp = await admin_full_client.delete(f"/api/teacher/labs/{lid}")
        assert resp.status_code == 204
        r = await db_session.execute(select(Lab).where(Lab.id == lid))
        lab = r.scalar_one_or_none()
        assert lab is not None
        assert lab.is_deleted is True

    async def test_already_deleted_404(self, admin_full_client, seed_full):
        lid = seed_full["deleted_lab"].id
        resp = await admin_full_client.delete(f"/api/teacher/labs/{lid}")
        assert resp.status_code == 404

    async def test_student_rejected_403(self, student_full_client, seed_full):
        resp = await student_full_client.delete(f"/api/teacher/labs/{seed_full['lab'].id}")
        assert resp.status_code == 403


class TestAdminUpdateLab:
    """Admin can lock/unlock any lab, bypassing ownership — the
    lab in seed_full is owned by `teacher`, never by the admin."""

    async def test_admin_locks_lab_it_does_not_own(self, admin_full_client, seed_full, db_session):
        lid = seed_full["lab"].id
        resp = await admin_full_client.put(f"/api/teacher/labs/{lid}", json={"is_active": False})
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False
        r = await db_session.execute(select(Lab).where(Lab.id == lid))
        assert r.scalar_one().is_active is False

    async def test_admin_unlocks_lab(self, admin_full_client, seed_full):
        lid = seed_full["lab"].id
        await admin_full_client.put(f"/api/teacher/labs/{lid}", json={"is_active": False})
        resp = await admin_full_client.put(f"/api/teacher/labs/{lid}", json={"is_active": True})
        assert resp.status_code == 200
        assert resp.json()["is_active"] is True

    async def test_admin_renames_lab(self, admin_full_client, seed_full):
        lid = seed_full["lab"].id
        resp = await admin_full_client.put(f"/api/teacher/labs/{lid}", json={"name": "Locked Lab"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Locked Lab"

    async def test_nonexistent_lab_404(self, admin_full_client):
        resp = await admin_full_client.put(f"/api/teacher/labs/{uuid.uuid4()}", json={"is_active": False})
        assert resp.status_code == 404

    async def test_student_rejected_403(self, student_full_client, seed_full):
        resp = await student_full_client.put(
            f"/api/teacher/labs/{seed_full['lab'].id}", json={"is_active": False})
        assert resp.status_code == 403


class TestAdminClassAnalyticsDetails:
    """The teacher Analytics view, for any class, without owning it."""

    async def test_class_details(self, admin_full_client, seed_full):
        resp = await admin_full_client.get(
            f"/api/teacher/analytics/classes/{seed_full['class'].id}/details")
        assert resp.status_code == 200
        body = resp.json()
        assert body["overview"]["members"] == 2
        assert body["overview"]["questions"] == 2
        assert {s["username"] for s in body["students"]} == {"student_a", "student_b"}

    async def test_one_lab(self, admin_full_client, seed_full):
        resp = await admin_full_client.get(
            f"/api/teacher/analytics/classes/{seed_full['class'].id}/details",
            params={"lab_id": str(seed_full["lab"].id)})
        assert resp.status_code == 200
        assert resp.json()["lab_id"] == str(seed_full["lab"].id)

    async def test_lab_of_another_class_404(self, admin_full_client, seed_full, db_session):
        other = Class(name="Other", teacher_id=seed_full["teacher2"].id, invite_code="OTH001")
        db_session.add(other)
        await db_session.flush()
        other_lab = Lab(class_id=other.id, name="Other Lab")
        db_session.add(other_lab)
        await db_session.commit()
        resp = await admin_full_client.get(
            f"/api/teacher/analytics/classes/{seed_full['class'].id}/details",
            params={"lab_id": str(other_lab.id)})
        assert resp.status_code == 404

    async def test_unknown_class_404(self, admin_full_client):
        resp = await admin_full_client.get(f"/api/teacher/analytics/classes/{uuid.uuid4()}/details")
        assert resp.status_code == 404

    async def test_student_rejected_403(self, student_full_client, seed_full):
        resp = await student_full_client.get(
            f"/api/teacher/analytics/classes/{seed_full['class'].id}/details")
        assert resp.status_code == 403


# ===================================================================
# PUT /api/admin/users/{id}/password  (admin reset)
# ===================================================================

class TestAdminResetPassword:
    async def test_reset_gives_the_default_password_and_forces_a_change(self, admin_client, seed_users, db_session):
        target = seed_users["student_a"]
        resp = await admin_client.put(f"/api/admin/users/{target.id}/password")
        assert resp.status_code == 200 and resp.json()["must_change_password"] is True
        await db_session.refresh(target)
        assert verify_password("123456", target.hashed_password) and target.must_change_password

        # Until a new password is chosen, only /me and change-password answer.
        token = create_access_token(user_id=target.id)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test",
                               headers={"Authorization": f"Bearer {token}"}) as student:
            assert (await student.get("/api/student/classes")).json()["detail"] == "password_change_required"
            me = await student.get("/api/auth/me")
            assert me.status_code == 200 and me.json()["must_change_password"] is True
            same = await student.post("/api/auth/change-password", json={"new_password": "123456"})
            assert same.status_code == 400 and same.json()["detail"] == "choose_another_password"
            ok = await student.post("/api/auth/change-password", json={"new_password": "my-own-pw"})
            assert ok.status_code == 200
            assert (await student.get("/api/student/classes")).status_code == 200
        await db_session.refresh(target)
        assert verify_password("my-own-pw", target.hashed_password) and not target.must_change_password

    async def test_a_normal_change_still_needs_the_old_password(self, student_client):
        resp = await student_client.post("/api/auth/change-password", json={"new_password": "another-pw"})
        assert resp.status_code == 400 and resp.json()["detail"] == "Old password is incorrect"

    async def test_nonexistent_user_404(self, admin_client):
        resp = await admin_client.put(f"/api/admin/users/{uuid.uuid4()}/password")
        assert resp.status_code == 404

    async def test_student_cannot_reset_403(self, student_client, seed_users):
        resp = await student_client.put(f"/api/admin/users/{seed_users['student_b'].id}/password")
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# GET /api/admin/documents
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_admin_documents_lists_every_upload_with_its_state(admin_full_client, db_session, seed_full):
    from backend.app.models import Document, DocumentRevision, DocumentStatus

    teacher, cls, lab = seed_full["teacher"], seed_full["class"], seed_full["lab"]

    def doc(name, **kw):
        kw.setdefault("class_id", cls.id)
        return Document(id=uuid.uuid4(), filename=name, storage_path="/x", content_hash=uuid.uuid4().hex,
                        uploaded_by=teacher.id, **kw)

    ready = doc("ready.pdf", lab_id=lab.id, status=DocumentStatus.indexed, page_count=12)
    failed = doc("broken.pdf", structured=True)                      # class-wide, never published
    gone = doc("gone.pdf", lab_id=lab.id, lifecycle="deleted")
    in_deleted_class = doc("old.pdf", class_id=seed_full["deleted_class"].id)
    in_deleted_lab = doc("old-lab.pdf", lab_id=seed_full["deleted_lab"].id)
    db_session.add_all([ready, failed, gone, in_deleted_class, in_deleted_lab])
    await db_session.flush()
    now = datetime.now(timezone.utc)
    db_session.add_all([
        DocumentRevision(document_id=failed.id, source_version_id=uuid.uuid4(), created_by=teacher.id,
                         processing_state="queued", created_at=now - timedelta(hours=1)),
        DocumentRevision(document_id=failed.id, source_version_id=uuid.uuid4(), created_by=teacher.id,
                         processing_state="failed", report={"error_code": "mineru_timeout"}, created_at=now),
    ])
    await db_session.commit()

    resp = await admin_full_client.get("/api/admin/documents")
    assert resp.status_code == 200
    rows = resp.json()
    assert [r["filename"] for r in rows] == ["broken.pdf", "ready.pdf"]  # newest upload first
    broken, ok = rows
    assert broken["class_name"] == "Admin Test Class" and broken["lab_name"] is None
    assert broken["uploaded_by"] == "teacher1"
    assert broken["latest_revision"]["processing_state"] == "failed"   # the newest revision
    assert broken["latest_revision"]["error_code"] == "mineru_timeout"
    assert ok["lab_name"] == "Admin Test Lab" and ok["status"] == "indexed" and ok["page_count"] == 12
    assert ok["latest_revision"] is None


@pytest.mark.asyncio
async def test_admin_documents_is_admin_only(student_client):
    resp = await student_client.get("/api/admin/documents")
    assert resp.status_code == 403


class TestSharedClassRoutes:
    """The class routes an admin shares with the class's teacher: another
    teacher stays out, the admin and the owner get in."""

    async def test_another_teacher_is_refused_and_the_admin_is_not(self, db_session, seed_full):
        cls, lab = seed_full["class"], seed_full["lab"]
        routes = [("get", f"/api/teacher/classes/{cls.id}/labs", None),
                  ("get", f"/api/teacher/classes/{cls.id}/students", None),
                  ("get", f"/api/teacher/analytics/classes/{cls.id}/details", None),
                  ("put", f"/api/teacher/labs/{lab.id}", {"name": "Renamed"})]
        for user, allowed in ((seed_full["teacher2"], False), (seed_full["admin"], True),
                              (seed_full["teacher"], True)):
            async with await make_client(db_session, user) as client:
                for method, url, body in routes:
                    resp = await getattr(client, method)(url, **({"json": body} if body else {}))
                    assert (resp.status_code == 200) == allowed, (user.username, url, resp.status_code)
                    if not allowed:
                        assert resp.status_code == 403
        # Other teacher routes stay the owner's alone, even for an admin.
        async with await make_client(db_session, seed_full["admin"]) as client:
            assert (await client.get(f"/api/teacher/classes/{cls.id}/documents")).status_code == 403
