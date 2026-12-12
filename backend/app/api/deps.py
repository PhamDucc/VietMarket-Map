"""Dependency dùng chung cho endpoint. Tuần 5 thêm người dùng hiện tại và kiểm tra gói dịch vụ."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]
