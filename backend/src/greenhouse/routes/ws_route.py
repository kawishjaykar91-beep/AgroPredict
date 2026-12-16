"""WebSocket endpoint that streams ``reading``, ``alert``, and ``actuator`` events."""

from __future__ import annotations

import asyncio
import logging

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from greenhouse import auth as auth_module
from greenhouse.ingestion_service import is_station_authorized_user, resolve_station_owner_id
from greenhouse.models import User

log = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    """Accept a WebSocket, subscribe to events, and forward each event.

    Browsers can't attach custom headers to a WebSocket handshake, so the
    JWT access token is passed as a query parameter instead of a bearer
    header. It's still verified the same way as everywhere else in the API.
    """
    settings = ws.app.state.settings
    token = ws.query_params.get("token", "")
    try:
        payload = auth_module.decode_access_token(
            token, secret_key=settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )
    except jwt.PyJWTError:
        await ws.close(code=1008)  # policy violation
        return

    username = str(payload.get("sub", ""))
    session_factory = getattr(ws.app.state, "session_factory", None)
    user: User | None = None
    user_id: int | None = None
    user_role: str = ""
    station_owner_id: int | None = None
    if session_factory is not None and username:
        with session_factory() as session:
            user = session.execute(
                select(User).where(User.username == username)
            ).scalar_one_or_none()
            if user is not None:
                user_id = user.id
                user_role = user.role
            station_owner_id = resolve_station_owner_id(session, settings)

    is_station_auth = is_station_authorized_user(user, station_owner_id) if user is not None else False

    hub = ws.app.state.ws_hub
    bus = ws.app.state.event_bus

    if not await hub.try_reserve():
        # Reject before accepting the handshake.
        await ws.close(code=1013)
        return

    await ws.accept()
    queue = await bus.subscribe()

    async def send_loop() -> None:
        try:
            while True:
                message = await queue.get()
                if isinstance(message, dict):
                    msg_type = message.get("type")
                    if msg_type == "alert":
                        data = message.get("data")
                        if isinstance(data, dict):
                            item_owner = data.get("owner_id")
                            is_demo = bool(data.get("is_demo", False))
                            if is_demo or item_owner == user_id:
                                pass
                            elif is_station_auth and station_owner_id is not None and item_owner in (station_owner_id, None):
                                pass
                            else:
                                continue
                    elif msg_type == "reading":
                        data = message.get("data")
                        if isinstance(data, dict):
                            item_owner = data.get("owner_id")
                            is_simulated = bool(data.get("is_simulated", False))
                            source = str(data.get("source", ""))
                            is_public_ref = is_simulated or source in ("simulator", "open-meteo", "nasa-power")
                            if is_public_ref or item_owner == user_id:
                                pass
                            elif is_station_auth and station_owner_id is not None and item_owner == station_owner_id:
                                pass
                            else:
                                continue
                await ws.send_json(message)
        except WebSocketDisconnect:
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("ws send loop ended: %s", exc)

    async def recv_loop() -> None:
        # We don't expect any payload from the client; consuming reads is
        # the simplest way to detect disconnects promptly.
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            return
        except Exception:  # noqa: BLE001
            return

    sender = asyncio.create_task(send_loop())
    receiver = asyncio.create_task(recv_loop())
    try:
        _done, pending = await asyncio.wait([sender, receiver], return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
    finally:
        await bus.unsubscribe(queue)
        await hub.release()
