import threading
import time

from ivs_engine.worker import LatestWorker


def collect(count):
    """Penampung hasil, dan tanda saat jumlahnya sudah tercapai."""
    results, enough = [], threading.Event()

    def work(t_ms, item):
        results.append((t_ms, item))
        if len(results) >= count:
            enough.set()

    return results, enough, work


def test_at_most_five_per_second():
    results, enough, work = collect(5)
    worker = LatestWorker(work, fps=5)
    accepted = [t_ms for t_ms in (round(n * 1000 / 15) for n in range(15)) if worker.put(t_ms, None)]
    worker.stop()
    assert accepted == [0, 200, 400, 600, 800]


def test_late_frames_are_skipped():
    started, release = threading.Event(), threading.Event()
    results, enough, record = collect(2)

    def work(t_ms, item):
        started.set()
        assert release.wait(5)
        record(t_ms, item)

    worker = LatestWorker(work, fps=5)
    worker.put(0, "a")
    assert started.wait(5)
    for t_ms, item in ((200, "b"), (400, "c"), (600, "d")):
        worker.put(t_ms, item)
    release.set()
    assert enough.wait(5)
    worker.stop()
    assert results == [(0, "a"), (600, "d")]


def test_error_does_not_stop_the_worker():
    results, enough, record = collect(1)
    failed = threading.Event()

    def work(t_ms, item):
        if t_ms == 0:
            failed.set()
            raise RuntimeError("rusak")
        record(t_ms, item)

    worker = LatestWorker(work, fps=5)
    worker.put(0, None)
    assert failed.wait(5)
    worker.put(200, None)
    assert enough.wait(5)
    worker.stop()


def test_clock_going_back_is_accepted():
    worker = LatestWorker(lambda t_ms, item: None, fps=5)
    assert worker.put(60_000, None) and worker.put(0, None)
    worker.stop()


def test_stop_waits_for_the_frame_being_processed():
    started, results = threading.Event(), []

    def work(t_ms, item):
        started.set()
        time.sleep(0.1)
        results.append(t_ms)

    worker = LatestWorker(work, fps=5)
    worker.put(0, None)
    assert started.wait(5)
    worker.stop()
    assert results == [0]
