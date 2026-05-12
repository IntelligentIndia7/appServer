import time

from app.integrations.circuit import CircuitBreaker


def test_circuit_opens_and_recovers():
    cb = CircuitBreaker(failure_threshold=2, recovery_seconds=0.1)
    assert cb.allow() is True
    cb.record_failure()
    cb.record_failure()
    assert cb.allow() is False
    time.sleep(0.15)
    assert cb.allow() is True
