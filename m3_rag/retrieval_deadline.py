"""Per-request deadline and bounded isolation for local retrieval."""
from queue import Empty, Queue
from threading import BoundedSemaphore, Thread
from time import perf_counter


RETURN_RESERVE_SECONDS = 0.01


class RetrievalDeadline(TimeoutError):
    pass


class RetrievalBusy(RuntimeError):
    pass


def remaining(deadline):
    seconds = deadline - perf_counter()
    if seconds <= 0:
        raise RetrievalDeadline("retrieval deadline exceeded")
    return seconds


class DeadlineRunner:
    """One bounded worker. An unfinished timed-out call may hold the slot until it exits."""
    def __init__(self):
        self.slot = BoundedSemaphore(1)

    def call(self, operation, deadline):
        remaining(deadline)
        if not self.slot.acquire(blocking=False):
            raise RetrievalBusy("retrieval worker still busy")
        delivery = Queue(maxsize=1)

        def work():
            try:
                value = True, operation(deadline)
            except Exception as error:
                value = False, error
            finally:
                self.slot.release()
            delivery.put_nowait(value)

        try:
            Thread(target=work, daemon=True, name="m3-retrieval").start()
        except BaseException:
            self.slot.release()
            raise
        try:
            completed, value = delivery.get(timeout=remaining(deadline - RETURN_RESERVE_SECONDS))
        except Empty as error:
            raise RetrievalDeadline("retrieval deadline exceeded") from error
        remaining(deadline)
        if not completed:
            raise value
        return value
