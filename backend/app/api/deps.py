"""Dependency dùng chung cho endpoint. Tuần 5 thêm người dùng hiện tại (`require_user`).

Không chia gói dịch vụ: mọi tài khoản dùng được hết tính năng; chỉ lưu dự án và xuất PDF cần đăng nhập.
"""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]
