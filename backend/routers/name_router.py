from fastapi import APIRouter, Depends
from core.auth import AuthHandler
from core.agent import generate_names
from schemas.name import NameIn,NameOut


auth_handler = AuthHandler()


router = APIRouter(prefix="/name")



@router.post("/",response_model=NameOut)
async def take_names(
        data: NameIn,
        user_id:int=Depends(auth_handler.auth_access_dependency)
):
    name_result=await generate_names(data)
    return NameOut(names=name_result.names)
