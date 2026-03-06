"""
jarvis/api/routes.py
API endpoint definitions.
All endpoints require Bearer token authentication.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from slowapi.util import get_remote_address

from jarvis.config import settings
from jarvis.services.ai_service import ask
from jarvis.services.system_service import get_system_status
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

router = APIRouter()
security = HTTPBearer()

# ------------------------------------------------------------------ #
#  Auth dependency
# ------------------------------------------------------------------ #

def _verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    if credentials.credentials != settings.API_SECRET_TOKEN:
        log.warning("Unauthorised API access attempt.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    return credentials.credentials


# ------------------------------------------------------------------ #
#  Schemas
# ------------------------------------------------------------------ #

class CommandRequest(BaseModel):
    text: str


class AppRequest(BaseModel):
    app_name: str


class CommandResponse(BaseModel):
    success: bool
    reply: str


# ------------------------------------------------------------------ #
#  Endpoints
# ------------------------------------------------------------------ #

@router.post("/command", response_model=CommandResponse)
async def command(
    request: Request,
    body: CommandRequest,
    token: str = Depends(_verify_token),
):
    """Send any text command to Jarvis (routed through AI if no match)."""
    log.info("API /command from %s: %r", get_remote_address(request), body.text)
    try:
        reply = ask(body.text)
        return CommandResponse(success=True, reply=reply)
    except Exception as exc:
        log.error("API command error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/shutdown", response_model=CommandResponse)
async def shutdown_pc(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    log.warning("Remote shutdown from %s", get_remote_address(request))
    subprocess.Popen(["shutdown", "/s", "/t", "10"])
    return CommandResponse(success=True, reply="Выключение через 10 секунд.")


@router.post("/restart", response_model=CommandResponse)
async def restart_pc(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    log.warning("Remote restart from %s", get_remote_address(request))
    subprocess.Popen(["shutdown", "/r", "/t", "10"])
    return CommandResponse(success=True, reply="Перезагрузка через 10 секунд.")


@router.post("/lock", response_model=CommandResponse)
async def lock_pc(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
    return CommandResponse(success=True, reply="Экран заблокирован.")


@router.post("/sleep", response_model=CommandResponse)
async def sleep_pc(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0", "1", "0"])
    return CommandResponse(success=True, reply="Переход в режим сна.")


@router.post("/volume_up", response_model=CommandResponse)
async def volume_up(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    try:
        from pycaw.pycaw import AudioUtilities
        device = AudioUtilities.GetSpeakers()
        vol = device.EndpointVolume
        new_vol = min(1.0, vol.GetMasterVolumeLevelScalar() + 0.1)
        vol.SetMasterVolumeLevelScalar(new_vol, None)
        return CommandResponse(success=True, reply=f"Громкость: {int(new_vol*100)}%")
    except Exception:
        subprocess.Popen(["powershell", "-Command",
            "(New-Object -com Shell.Application).SendKeys([char]175)"])
        return CommandResponse(success=True, reply="Громкость увеличена.")


@router.post("/volume_down", response_model=CommandResponse)
async def volume_down(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    try:
        from pycaw.pycaw import AudioUtilities
        device = AudioUtilities.GetSpeakers()
        vol = device.EndpointVolume
        new_vol = max(0.0, vol.GetMasterVolumeLevelScalar() - 0.1)
        vol.SetMasterVolumeLevelScalar(new_vol, None)
        return CommandResponse(success=True, reply=f"Громкость: {int(new_vol*100)}%")
    except Exception:
        subprocess.Popen(["powershell", "-Command",
            "(New-Object -com Shell.Application).SendKeys([char]174)"])
        return CommandResponse(success=True, reply="Громкость уменьшена.")


@router.post("/mute", response_model=CommandResponse)
async def mute_pc(request: Request, token: str = Depends(_verify_token)):
    import subprocess
    subprocess.Popen(["powershell", "-Command",
        "(New-Object -com Shell.Application).SendKeys([char]173)"])
    return CommandResponse(success=True, reply="Звук переключён.")


@router.post("/open_app", response_model=CommandResponse)
async def open_app(request: Request, body: AppRequest, token: str = Depends(_verify_token)):
    log.info("API /open_app: %s", body.app_name)
    reply = ask(f"open {body.app_name}")
    return CommandResponse(success=True, reply=reply)


@router.get("/system_status")
async def system_status(request: Request, token: str = Depends(_verify_token)):
    return get_system_status()
