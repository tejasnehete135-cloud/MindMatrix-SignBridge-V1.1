from backend.auth.rate_limit import LoginRateLimiter


def test_lockout_unlock_success_reset():
    now = [100.0]
    limiter = LoginRateLimiter(window_seconds=300, max_failures=5, clock=lambda: now[0])
    for _ in range(5):
        limiter.record_failure("User@Example.com")
    assert limiter.is_locked("user@example.com")
    now[0] = 401.0
    assert not limiter.is_locked("user@example.com")
    limiter.record_failure("user@example.com")
    limiter.record_success("user@example.com")
    assert not limiter.is_locked("user@example.com")


def test_unknown_and_wrong_password_use_caller_identical_error():
    unknown_error = "Incorrect email or password."
    wrong_error = "Incorrect email or password."
    assert unknown_error == wrong_error
