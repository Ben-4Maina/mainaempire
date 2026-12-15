import signal

import automatic_delivery_worker as worker


def test_sigterm_requests_worker_shutdown():
    worker._shutdown_requested.clear()

    worker._handle_shutdown(signal.SIGTERM, None)

    assert worker._shutdown_requested.is_set()
    worker._shutdown_requested.clear()
