"""Single-instance guard (FR-P1-001)."""

from __future__ import annotations

from uuid import uuid4

from cerberus.ui.single_instance import SingleInstanceGuard


def test_first_instance_acquires_and_second_is_rejected(qapp) -> None:
    key = f"cerberus-test-{uuid4()}"
    first = SingleInstanceGuard(key)
    second = SingleInstanceGuard(key)
    try:
        assert first.acquire()
        assert first.is_acquired
        assert second.acquire() is False
        assert second.is_acquired is False
    finally:
        first.release()
        second.release()


def test_released_key_can_be_reacquired(qapp) -> None:
    key = f"cerberus-test-{uuid4()}"
    first = SingleInstanceGuard(key)
    second = SingleInstanceGuard(key)
    try:
        assert first.acquire()
        first.release()
        assert first.is_acquired is False
        assert second.acquire()
    finally:
        first.release()
        second.release()
