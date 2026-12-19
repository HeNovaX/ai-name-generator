from pydantic import BaseModel, ConfigDict, Field


class NameSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=16, description="包含姓氏的完整中文姓名")
    reference: str = Field(min_length=1, description="典籍出处或文化意象")
    moral: str = Field(min_length=4, description="说明用字与寓意")


class NameResultSchema(BaseModel):
    """按本轮要求返回候选列表，补全时仅返回缺少的部分。"""

    names: list[NameSchema] = Field(min_length=1, max_length=5)
