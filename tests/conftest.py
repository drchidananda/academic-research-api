import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.base_class import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole

TEST_DATABASE_URL = settings.TEST_DATABASE_URL

connect_args = {"check_same_thread": False} if TEST_DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(TEST_DATABASE_URL, connect_args=connect_args)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def _create_test_schema():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session():
    """Each test runs inside an outer transaction that's rolled back at the
    end, so tests never see each other's data regardless of DB backend."""
    connection = engine.connect()
    trans = connection.begin()
    session: Session = TestingSessionLocal(bind=connection)

    # Support nested commits inside CRUD code (which calls db.commit()) by
    # restarting a SAVEPOINT after each commit/rollback.
    nested = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(sess, trans_):
        nonlocal nested
        if not nested.is_active:
            nested = connection.begin_nested()

    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _make_user(db_session, *, email: str, role: UserRole, password: str = "password123") -> User:
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=email.split("@")[0].title(),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_user(db_session) -> User:
    return _make_user(db_session, email="admin@test.com", role=UserRole.ADMIN)


@pytest.fixture()
def supervisor_user(db_session) -> User:
    return _make_user(db_session, email="supervisor@test.com", role=UserRole.SUPERVISOR)


@pytest.fixture()
def other_supervisor_user(db_session) -> User:
    return _make_user(db_session, email="supervisor2@test.com", role=UserRole.SUPERVISOR)


@pytest.fixture()
def student_user(db_session) -> User:
    return _make_user(db_session, email="student@test.com", role=UserRole.STUDENT)


@pytest.fixture()
def other_student_user(db_session) -> User:
    return _make_user(db_session, email="student2@test.com", role=UserRole.STUDENT)


@pytest.fixture()
def admin_headers(admin_user) -> dict[str, str]:
    return _auth_headers(admin_user)


@pytest.fixture()
def supervisor_headers(supervisor_user) -> dict[str, str]:
    return _auth_headers(supervisor_user)


@pytest.fixture()
def other_supervisor_headers(other_supervisor_user) -> dict[str, str]:
    return _auth_headers(other_supervisor_user)


@pytest.fixture()
def student_headers(student_user) -> dict[str, str]:
    return _auth_headers(student_user)


@pytest.fixture()
def other_student_headers(other_student_user) -> dict[str, str]:
    return _auth_headers(other_student_user)
