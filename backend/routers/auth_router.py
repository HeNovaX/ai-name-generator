from fastapi import APIRouter, Query, Depends, HTTPException
from typing import Annotated
from fastapi_mail import FastMail,MessageSchema,MessageType
from aiosmtplib import SMTPResponseException
from models import AsyncSession
from pydantic import EmailStr
from dependencies import get_session,get_mail
import string
import random
from schemas import ResponseOut
from repository.user_repo import EmailCodeRepository, UserRepository,User
from schemas.user import RegisterIn, UserCreateSchema, LoginIn,LoginOut
from core.auth import AuthHandler
router = APIRouter(prefix="/auth",tags=["user"])
auth_handler=AuthHandler()

@router.get("/code",response_model=ResponseOut)
async def get_email_code(
    email:Annotated[EmailStr,Query(...)],
    mail:FastMail=Depends(get_mail),
    session: AsyncSession = Depends(get_session)
):
    #生成四位数字的验证码
    source=string.digits*4
    code="".join(random.sample(source,4))
    #创建消息对象
    message=MessageSchema(
        subject="【agent课堂】注册验证码",
        recipients=[email],
        body=f"你的验证码为{code}，五分钟有效",
        subtype=MessageType.plain

    )
    try:
        await mail.send_message(message)
    except SMTPResponseException as e:
        if e.code == -1 and b"\x00\x00\x00" in str(e).encode():
            print("⚠️ 忽略 QQ 邮箱 SMTP 关闭阶段的非标准响应（邮件已成功发送）")
        else:
            raise HTTPException(500,detail="邮件发送失败")
    email_code_repo = EmailCodeRepository(session=session)
    await email_code_repo.create(str(email), code)
    return ResponseOut()


@router.post("/register",response_model=ResponseOut)
async def register(
        data:RegisterIn,
        session: AsyncSession = Depends(get_session)
):
    user_repo = UserRepository(session=session)
    #1.判断邮箱是否存在
    email_exist=await user_repo.email_is_exist(email=str(data.email))
    if email_exist:
        raise HTTPException(400,detail="该邮箱已经存在！")
    try:
        await user_repo.create(UserCreateSchema(email=str(data.email),
        password=data.password,username=data.username))
    except Exception as e:
        raise HTTPException(500,detail=str(e))
    return ResponseOut()
@router.post("/login",response_model=LoginOut)
async def login(
        data:LoginIn,
        session: AsyncSession = Depends(get_session)
):
    #1.创建user_repo对象
    user_repo = UserRepository(session=session)
    #2.根据邮箱查找用户
    user: User|None=await user_repo.get_by_email(str(data.email))
    if not user:
        raise HTTPException(400,detail="该用户不存在")
    if not user.check_password(data.password):
        raise HTTPException(400,"邮箱或密码错误")
    #3.生成JWToken
    tokens=auth_handler.encode_login_token(user.id)
    return {
        "user":user,
        "token":tokens['access_token']
    }





