import time

from vnpy.event import EVENT_TIMER, Event, EventEngine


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


def test_event_engine_stop_wakes_timer_immediately_without_spurious_event() -> None:
    engine: EventEngine = EventEngine(interval=10)
    timer_events: list[Event] = []

    def handler(event: Event) -> None:
        timer_events.append(event)

    engine.register(EVENT_TIMER, handler)
    engine.start()
    time.sleep(0.05)

    start_time: float = time.monotonic()
    engine.stop()
    elapsed: float = time.monotonic() - start_time

    assert elapsed < 2.5
    assert not engine._timer.is_alive()
    assert not engine._thread.is_alive()
    assert timer_events == []
    assert engine._queue.empty()


def test_event_engine_emits_timer_events_while_active() -> None:
    engine: EventEngine = EventEngine(interval=1)
    timer_events: list[Event] = []

    def handler(event: Event) -> None:
        timer_events.append(event)

    engine.register(EVENT_TIMER, handler)
    engine.start()
    try:
        deadline: float = time.monotonic() + 3
        while not timer_events and time.monotonic() < deadline:
            time.sleep(0.02)
        assert len(timer_events) >= 1
        assert timer_events[0].type == EVENT_TIMER
    finally:
        engine.stop()

    assert not engine._timer.is_alive()
    assert not engine._thread.is_alive()
