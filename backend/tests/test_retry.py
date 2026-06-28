from app.services.retry import retry_delay_seconds


def test_retry_delay_uses_backoff_with_cap(monkeypatch):
    monkeypatch.setattr("app.services.retry.random.randint", lambda start, end: 0)

    assert retry_delay_seconds(0) == 10
    assert retry_delay_seconds(1) == 20
    assert retry_delay_seconds(5) == 300
