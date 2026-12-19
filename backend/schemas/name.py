from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agent import NameSchema

HAN = "[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002FA1F]"
Character = Annotated[str, Field(pattern=f"^{HAN}$")]


class NameIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    surname: str = Field(pattern=f"^{HAN}{{1,2}}$", description="单姓或复姓")
    gender: Literal["不限", "男", "女"]
    length: Literal["不限", "单字", "两字"]
    other: str | None = Field("", max_length=500)
    exclude: list[Annotated[str, Field(min_length=1, max_length=16)]] = Field(
        default_factory=list, max_length=200, description="已展示的完整姓名"
    )
    style: str = Field("", max_length=40)
    taboo_chars: list[Character] = Field(default_factory=list, max_length=30)
    preferred_chars: list[Character] = Field(default_factory=list, max_length=30)
    source_type: str = Field("", max_length=40)
    avoid_rare: bool = True
    session_id: UUID | None = None

    @model_validator(mode="after")
    def check_preferences(self):
        if set(self.taboo_chars) & set(self.preferred_chars):
            raise ValueError("偏好字和避讳字不能重复")
        return self


class NameOut(BaseModel):
    names: list[NameSchema] = Field(min_length=1, max_length=5)
    session_id: UUID
    warning: str | None = None
