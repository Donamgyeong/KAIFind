"""App startup explicitly distinguishes disabled, invalid and resident models."""
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from library.text_analysis_types import AnalysisError
from main import lifespan


@pytest.fixture(autouse=True)
def isolate_notification_worker(monkeypatch):
    # This module tests analysis startup, including startup without any DB factory.
    # Notification lifecycle and real DB consumption have their own acceptance tests.
    class Worker:
        def __init__(self, factory):
            pass

        def start(self):
            pass

        async def close(self):
            pass

    monkeypatch.setattr('main.NotificationWorker', Worker)


def test_disabled_runtime_does_not_load_model():
    app = FastAPI(lifespan=lifespan)
    with TestClient(app):
        assert app.state.text_analysis_state == 'DISABLED'
        assert app.state.text_analysis_runtime is None


def test_enabled_runtime_fails_startup_if_assets_are_missing(monkeypatch, tmp_path):
    monkeypatch.setenv('TEXT_ANALYSIS_ENABLED', 'true')
    monkeypatch.setenv('TEXT_ANALYSIS_MODEL_DIR', str(tmp_path))
    app = FastAPI(lifespan=lifespan)
    with pytest.raises(AnalysisError, match='MODEL_ASSETS_INVALID'):
        with TestClient(app):
            pass
    assert app.state.text_analysis_state == 'FAILED'
    assert app.state.text_analysis_runtime is None


@pytest.mark.skipif(os.getenv('RUN_REAL_TEXT_ANALYSIS_TESTS') != 'true',
                    reason='Set RUN_REAL_TEXT_ANALYSIS_TESTS=true after preparing model assets')
def test_app_initializes_policy_and_keeps_one_model_until_shutdown(monkeypatch, auth_runtime):
    from sqlalchemy import text

    with auth_runtime.sync_engine.begin() as db:
        db.execute(text('TRUNCATE matching_runtime, matching_policies, text_analysis_profiles CASCADE'))

    monkeypatch.setattr('main.session_factory', lambda: auth_runtime.factory)
    monkeypatch.setenv('TEXT_ANALYSIS_ENABLED', 'true')
    app = FastAPI(lifespan=lifespan)
    with TestClient(app):
        runtime = app.state.text_analysis_runtime
        assert runtime.ready and runtime.load_count == 1
        assert app.state.text_analysis_state == 'READY'
        with auth_runtime.sync_engine.connect() as db:
            assert db.execute(text('''
                SELECT profile.fingerprint, runtime.generation
                FROM matching_runtime AS runtime
                JOIN matching_policies AS policy ON policy.id = runtime.active_policy_id
                JOIN text_analysis_profiles AS profile ON profile.id = policy.analysis_profile_id
            ''')).one() == (runtime.profile['fingerprint'], 1)
    assert app.state.text_analysis_runtime is None
    assert app.state.text_analysis_state == 'STOPPED'
    assert not runtime.ready
    with auth_runtime.sync_engine.begin() as db:
        db.execute(text('TRUNCATE matching_runtime, matching_policies, text_analysis_profiles CASCADE'))


@pytest.mark.parametrize('code', ['MATCHING_POLICY_INVALID', 'ANALYSIS_PROFILE_MISMATCH'])
def test_policy_failure_closes_model_before_startup_completes(monkeypatch, code):
    class Runtime:
        closed = False
        profile = {}

        def __init__(self, settings):
            pass

        async def start(self):
            pass

        async def close(self):
            Runtime.closed = True
            return True

    class Session:
        def begin(self):
            return self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

    async def reject(db, profile, *, now):
        raise AnalysisError(code)

    monkeypatch.setenv('TEXT_ANALYSIS_ENABLED', 'true')
    monkeypatch.setattr('main.TranslationRuntime', Runtime)
    monkeypatch.setattr('main.session_factory', lambda: Session)
    monkeypatch.setattr('main.initialize_policy', reject)
    app = FastAPI(lifespan=lifespan)
    with pytest.raises(AnalysisError, match=code), TestClient(app):
        pass
    assert Runtime.closed and app.state.text_analysis_state == 'FAILED'
    assert app.state.text_analysis_runtime is None
