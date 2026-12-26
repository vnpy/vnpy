import time
from threading import Event as ThreadEvent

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


def test_unregistering_during_dispatch_keeps_other_handlers() -> None:
    """Each phase delivers to the handlers registered when that phase starts."""
    engine: EventEngine = EventEngine()
    done: ThreadEvent = ThreadEvent()
    seen: list[tuple[str, int]] = []

    def once(event: Event) -> None:
        seen.append(("once", event.data))
        engine.unregister(event.type, once)
        engine.register(event.type, added)
        engine.register_general(general)

    def regular(event: Event) -> None:
        seen.append(("regular", event.data))

    def added(event: Event) -> None:
        seen.append(("added", event.data))

    def general_once(event: Event) -> None:
        if event.type == "eTest":
            seen.append(("general_once", event.data))
            engine.unregister_general(general_once)

    def general(event: Event) -> None:
        if event.type == "eTest":
            seen.append(("general", event.data))
            if event.data == 2:
                done.set()

    engine.register("eTest", once)
    engine.register("eTest", regular)
    engine.register_general(general_once)
    engine.start()
    try:
        engine.put(Event("eTest", 1))
        engine.put(Event("eTest", 2))
        assert done.wait(2)
    finally:
        engine.stop()

    assert seen == [
        ("once", 1), ("regular", 1), ("general_once", 1), ("general", 1),
        ("regular", 2), ("added", 2), ("general", 2),
    ]
