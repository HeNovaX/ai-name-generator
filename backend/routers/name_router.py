from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from core.agent import GenerationUnavailable, generate_names
from core.auth import AuthHandler
from schemas.name import NameIn, NameOut
from services.name_validator import BATCH_SIZE

auth_handler = AuthHandler()
router = APIRouter(prefix="/name")


@router.post("/", response_model=NameOut, response_model_exclude_none=True)
async def take_names(
    data: NameIn,
    user_id: int = Depends(auth_handler.auth_access_dependency),
):
    try:
        result = await generate_names(data)
    except GenerationUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if not result.names:
        raise HTTPException(502, "未生成合格姓名，请调整条件后重试")
    warning = None
    if len(result.names) < BATCH_SIZE:
        reason = "模型服务中断" if result.interrupted else "本轮未凑齐 5 个名字"
        warning = f"{reason}，仅展示通过检查的 {len(result.names)} 个。"
    return NameOut(
        names=result.names,
        session_id=data.session_id or uuid4(),
        warning=warning,
    )
