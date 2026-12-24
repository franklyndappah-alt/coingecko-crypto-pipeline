import pytest

from src.config import REQUIRED_SETTINGS, check_config, get_db_url

FAKE = "fake-value-123"


def set_all_settings(monkeypatch):
    for name in REQUIRED_SETTINGS:
        monkeypatch.setenv(name, FAKE)


def test_all_settings_present_passes(monkeypatch):
    set_all_settings(monkeypatch)
    check_config()          # must not raise


def test_missing_setting_is_named_in_the_error(monkeypatch):
    set_all_settings(monkeypatch)
    monkeypatch.delenv("POSTGRES_PASSWORD")
    with pytest.raises(ValueError) as error:
        check_config()
    assert "POSTGRES_PASSWORD" in str(error.value)


def test_error_message_never_contains_setting_values(monkeypatch):
    set_all_settings(monkeypatch)
    monkeypatch.delenv("POSTGRES_PASSWORD")
    with pytest.raises(ValueError) as error:
        check_config()
    assert FAKE not in str(error.value)


def test_db_url_hides_the_password(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "tester")
    monkeypatch.setenv("POSTGRES_PASSWORD", "s3cret-pass")
    monkeypatch.setenv("POSTGRES_DB", "testdb")
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    shown = get_db_url().render_as_string(hide_password=True)
    assert "s3cret-pass" not in shown
    assert "testdb" in shown


# What monkeypatch is: a pytest tool that changes environment variables only for the duration of one test, 
# then puts everything back. That means these tests use fake values and never touch your real .env or your real password, 
# and they behave the same on any computer.