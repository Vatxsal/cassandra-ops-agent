"""Cassandra session management with retry and a prepared-statement cache."""

from __future__ import annotations

import time
from threading import Lock

from cassandra.auth import PlainTextAuthProvider
from cassandra.cluster import Cluster, Session
from cassandra.query import PreparedStatement

from ..config import get_settings

_CONNECT_INTERVAL_SECONDS = 2.0

_session: Session | None = None
_session_lock = Lock()

_prepared: dict[str, PreparedStatement] = {}
_prepared_lock = Lock()


def _build_cluster() -> Cluster:
    """Create a Cluster from settings, adding auth only when configured."""
    settings = get_settings()
    auth_provider = None
    if settings.cassandra_username:
        auth_provider = PlainTextAuthProvider(
            username=settings.cassandra_username,
            password=settings.cassandra_password,
        )
    return Cluster(
        contact_points=settings.hosts,
        port=settings.cassandra_port,
        auth_provider=auth_provider,
    )


def _connect_with_retry(cluster: Cluster, keyspace: str | None) -> Session:
    """Connect, retrying for up to the configured timeout because Cassandra starts slowly."""
    settings = get_settings()
    timeout_seconds = settings.cassandra_connect_timeout_seconds
    deadline = time.monotonic() + timeout_seconds
    last_error: Exception | None = None
    while True:
        try:
            return cluster.connect(keyspace)
        except Exception as exc:  # noqa: BLE001 - any driver failure is retryable here
            last_error = exc
            if time.monotonic() >= deadline:
                break
            time.sleep(_CONNECT_INTERVAL_SECONDS)

    cluster.shutdown()
    raise RuntimeError(
        "Could not connect to Cassandra at "
        f"{settings.hosts}:{settings.cassandra_port} within "
        f"{timeout_seconds:.0f}s. Is Cassandra running "
        "(`docker compose up -d`)?"
    ) from last_error


def open_session(keyspace: str | None = None) -> Session:
    """Open a new, uncached session (retrying up to 30s)."""
    return _connect_with_retry(_build_cluster(), keyspace)


def get_session() -> Session:
    """Return the cached session bound to the configured keyspace."""
    global _session
    if _session is not None:
        return _session
    with _session_lock:
        if _session is None:
            _session = open_session(get_settings().cassandra_keyspace)
    return _session


def get_prepared(cql: str) -> PreparedStatement:
    """Return a cached PreparedStatement for ``cql``, preparing it once."""
    statement = _prepared.get(cql)
    if statement is not None:
        return statement
    with _prepared_lock:
        statement = _prepared.get(cql)
        if statement is None:
            statement = get_session().prepare(cql)
            _prepared[cql] = statement
    return statement
