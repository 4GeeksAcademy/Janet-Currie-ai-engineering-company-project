"""Authenticated Server-Sent Events for RFP arrivals."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, StreamingResponse

from app.auth.security import decode_token, get_current_user, oauth2_scheme
from app.notifications.journal import CursorError, resolve_cursor
from app.notifications.stream import event_stream

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/stream", response_model=None)
async def notification_stream(
    request: Request,
    token: str = Depends(oauth2_scheme),
    user: dict = Depends(get_current_user),
) -> StreamingResponse | JSONResponse:
    try:
        mode, cursor = resolve_cursor(request.headers.get("last-event-id"))
    except CursorError as exc:
        if exc.code == "invalid":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid cursor") from None
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"recovery_code": "cursor_expired"})

    payload = decode_token(token)
    try:
        token_exp = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = int(user["id"])
    stream = event_stream(
        request,
        mode=mode,
        cursor=cursor,
        user_id=user_id,
        token_exp=token_exp,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
