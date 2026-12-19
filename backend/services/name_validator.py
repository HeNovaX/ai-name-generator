"""Validate individual candidates without discarding a whole batch."""
import re

from pydantic import ValidationError

from schemas.agent import NameSchema
from schemas.name import HAN, NameIn

BATCH_SIZE = 5


def rejection_reason(item: NameSchema, request: NameIn, seen: set[str]) -> str | None:
    name = item.name
    if not name.startswith(request.surname):
        return "姓氏不符"
    given = name[len(request.surname):]
    if not re.fullmatch(f"{HAN}+", given):
        return "名字须为非空汉字"
    size = {"单字": 1, "两字": 2}.get(request.length)
    if size and len(given) != size:
        return "名字字数不符，不含姓氏"
    if set(given).intersection(request.taboo_chars):
        return "含避讳字"
    if name in seen:
        return "姓名重复或已排除"
    if not any(c.isalnum() for c in item.reference):
        return "请提供出处或意象"
    if sum(c.isalnum() for c in item.moral) < 4:
        return "寓意需至少四个有效字符"
    return None


def select_candidates(raw, request: NameIn, accepted: list[NameSchema]) -> list[str]:
    """Append only valid new names. Return bounded feedback, never raw model prose."""
    rows = raw.get("names") if isinstance(raw, dict) else None
    if not isinstance(rows, list) or not rows:
        return ["缺少有效的 names 数组"]
    seen = set(request.exclude) | {item.name for item in accepted}
    errors = []
    for i, row in enumerate(rows, 1):
        if len(accepted) == BATCH_SIZE:
            break
        try:
            item = NameSchema.model_validate(row)
        except ValidationError:
            errors.append(f"第{i}项需要有效的 name、reference 和 moral")
            continue
        reason = rejection_reason(item, request, seen)
        if reason:
            errors.append(f"第{i}项{reason}")
            continue
        accepted.append(item)
        seen.add(item.name)
    if len(accepted) < BATCH_SIZE and not errors:
        errors.append("返回数量不足")
    return errors[:BATCH_SIZE]
