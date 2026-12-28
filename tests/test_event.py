import time

from vnpy.event import Event, EventEngine


def test_event_engine_calls_registered_handler_once() -> None:
    engine: EventEngine = EventEngine()
    seen: list[int] = []

    def handler(event: Event) -> None:
        data: object = event.data
        assert isinstance(data, int)
        seen.append(data)

    engine.register("eTest", handler)
    engine.register("eTest", handler)
    engine.start()
    try:
        engine.put(Event("eTest", 7))
        deadline: float = time.monotonic() + 2
        while not seen and time.monotonic() < deadline:
            time.sleep(0.01)
        assert seen == [7]
    finally:
        engine.stop()

    assert not engine._thread.is_alive()
    assert not engine._timer.is_alive()


def test_event_engine_stop_before_start_is_noop() -> None:
    engine: EventEngine = EventEngine()
    engine.stop()

    assert not engine._active
    assert not engine._thread.is_alive()
    assert not engine._timer.is_alive()


def test_event_engine_start_and_stop_are_idempotent() -> None:
    engine: EventEngine = EventEngine()
    engine.start()
    try:
        first_thread = engine._thread
        first_timer = engine._timer

        engine.start()

        assert engine._active
        assert engine._thread is first_thread
        assert engine._timer is first_timer
        assert engine._thread.is_alive()
        assert engine._timer.is_alive()
    finally:
        engine.stop()

    engine.stop()

    assert not engine._active
    assert not engine._thread.is_alive()
    assert not engine._timer.is_alive()


def test_event_engine_restart_recreates_threads_and_processes_events() -> None:
    engine: EventEngine = EventEngine()
    seen: list[int] = []

    def handler(event: Event) -> None:
        data: object = event.data
        assert isinstance(data, int)
        seen.append(data)

    engine.register("eTest", handler)

    engine.start()
    first_thread = engine._thread
    first_timer = engine._timer
    try:
        engine.put(Event("eTest", 1))
        deadline: float = time.monotonic() + 2
        while len(seen) < 1 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert seen == [1]
    finally:
        engine.stop()

    engine.start()
    try:
        assert engine._thread is not first_thread
        assert engine._timer is not first_timer
        assert engine._thread.is_alive()
        assert engine._timer.is_alive()

        engine.put(Event("eTest", 2))
        deadline = time.monotonic() + 2
        while len(seen) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert seen == [1, 2]
    finally:
        engine.stop()

    assert not engine._thread.is_alive()
    assert not engine._timer.is_alive()


def test_event_engine_stop_from_handler_does_not_raise() -> None:
    engine: EventEngine = EventEngine()
    errors: list[Exception] = []

    def handler(event: Event) -> None:
        try:
            engine.stop()
        except Exception as exc:
            errors.append(exc)

    engine.register("eStop", handler)
    engine.start()
    try:
        engine.put(Event("eStop"))
        engine._thread.join(timeout=5)
    finally:
        engine.stop()

    assert not errors
    assert not engine._active
    assert not engine._thread.is_alive()
    assert not engine._timer.is_alive()
