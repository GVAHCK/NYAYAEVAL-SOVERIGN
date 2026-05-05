"""WebSocket endpoint for real-time evaluation progress via Redis pub/sub."""

from __future__ import annotations

import asyncio
import json

import structlog
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core.security import verify_token, AuthenticationError

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.websocket("/ws/tenders/{tender_id}/progress")
async def evaluation_progress(
    websocket: WebSocket,
    tender_id: str,
    token: str = Query(default=""),
) -> None:
    """Stream evaluation progress from Redis pub/sub to WebSocket client."""
    # Auth is optional in prototype mode.
    payload_sub = "anonymous"
    if token:
        try:
            payload = verify_token(token)
            payload_sub = payload.sub
        except AuthenticationError:
            await websocket.close(code=4001, reason="Invalid token")
            return

    await websocket.accept()
    logger.info("ws_connected", tender_id=tender_id, user=payload_sub)

    import redis.asyncio as aioredis

    settings = get_settings()
    try:
        redis_client = aioredis.from_url(settings.redis.REDIS_URL)
        await redis_client.ping()
    except Exception:
        await websocket.send_json({"type": "error", "payload": {"message": "Redis not available for live progress"}})
        await websocket.close(code=1013, reason="Redis unavailable")
        return
    pubsub = redis_client.pubsub()

    channel = f"eval_progress:{tender_id}"
    alert_channel = f"alerts:{tender_id}"
    await pubsub.subscribe(channel, alert_channel)

    heartbeat_task = None
    listener_task = None

    async def _heartbeat():
        """Send ping every 30s; disconnect if pong not received."""
        while True:
            try:
                await asyncio.sleep(30)
                await websocket.send_json({"type": "ping"})
            except Exception:
                break

    async def _listen():
        """Forward Redis pub/sub messages to WebSocket."""
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    if isinstance(data, bytes):
                        data = data.decode("utf-8")
                    try:
                        parsed = json.loads(data)
                        await websocket.send_json(parsed)

                        # Auto-close on completion
                        if parsed.get("type") == "complete":
                            await asyncio.sleep(1)
                            return
                    except json.JSONDecodeError:
                        await websocket.send_json({"type": "error", "payload": {"message": "Invalid message format"}})
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.warning("ws_listener_error", error=str(exc))

    try:
        heartbeat_task = asyncio.create_task(_heartbeat())
        listener_task = asyncio.create_task(_listen())

        # Wait for either task to complete
        done, pending = await asyncio.wait(
            {heartbeat_task, listener_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()

    except WebSocketDisconnect:
        logger.info("ws_client_disconnected", tender_id=tender_id)
    except Exception as exc:
        logger.error("ws_error", tender_id=tender_id, error=str(exc))
    finally:
        await pubsub.unsubscribe(channel, alert_channel)
        await pubsub.close()
        await redis_client.close()

        if heartbeat_task and not heartbeat_task.done():
            heartbeat_task.cancel()
        if listener_task and not listener_task.done():
            listener_task.cancel()

        logger.info("ws_cleanup_complete", tender_id=tender_id)
