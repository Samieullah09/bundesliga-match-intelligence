from contextlib import contextmanager

from sqlalchemy import text


@contextmanager
def logged_step(engine, step_name):
    """Write a RUNNING row, then mark it SUCCESS or FAILED when the step ends."""
    with engine.begin() as conn:
        run_id = conn.execute(text(
            "INSERT INTO etl_run_log (pipeline_step, status) "
            "VALUES (:s, 'RUNNING') RETURNING run_id"), {"s": step_name}).scalar()
    try:
        yield run_id
    except Exception as error:
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE etl_run_log SET status = 'FAILED', finished_at = now(), "
                "error_message = :e WHERE run_id = :r"),
                {"e": str(error)[:1000], "r": run_id})
        raise
    else:
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE etl_run_log SET status = 'SUCCESS', finished_at = now() "
                "WHERE run_id = :r"), {"r": run_id})