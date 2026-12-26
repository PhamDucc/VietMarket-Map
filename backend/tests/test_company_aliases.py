import unicodedata
from typing import Any

import pytest

from app.services.company_aliases import brand_match


@pytest.mark.parametrize(
    ("registered", "place"),
    [
        ("Công ty TNHH Minh An", "Minh An"),
        ("CÔNG TY CỔ PHẦN DỊCH VỤ HÒA BÌNH", "Cty CP Dịch vụ Hoà Bình"),
        ("Công ty T.N.H.H. Một Thành Viên Đặng Gia", "Dang Gia Co., Ltd."),
        ("CTCP Bảo Minh", unicodedata.normalize("NFD", "Ｂａ̉ｏ Ｍｉｎｈ")),
        ("Doanh nghiệp tư nhân Phát Lộc", "DNTN Phát Lộc"),
        ("Công ty TNHH Hoàng Long JSC", "Hoang Long"),
        ("Ngân hàng TMCP Quân đội", "MB"),
        ("Ngân hàng Thương mại Cổ phần Quân đội", "MBBank"),
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "MB Bank - CN Cầu Giấy"),
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "MB Cầu Giấy"),
        ("Ngân hàng TMCP Việt Nam Thịnh Vượng", "VPBank"),
        ("Ngân hàng TMCP Việt Nam Thịnh Vượng - PGD Láng Hạ", "VP Bank - Phòng giao dịch Láng Hạ"),
        ("Ngân hàng TMCP Đầu tư và Phát triển Việt Nam", "BIDV"),
        ("Ngân hàng TMCP Đầu tư và Phát triển Việt Nam - Chi nhánh Thanh Xuân", "BIDV Thanh Xuân"),
        ("Ngân hàng TMCP Ngoại thương Việt Nam", "Vietcombank"),
        ("Ngân hàng TMCP Ngoại thương Việt Nam - Chi nhánh Ba Đình", "VCB - CN. Ba Đình"),
        ("Ngân hàng TMCP Sài Gòn - Hà Nội", "SHB"),
        ("Ngân hàng Nông nghiệp và Phát triển Nông thôn Việt Nam", "Agribank"),
        ("Chi nhánh Công ty TNHH Minh An tại Hà Nội", "Minh An - Chi nhánh Hà Nội"),
        ("Chi nhánh số 02 - Công ty TNHH Minh An", "Minh An - CN 2"),
        ("Công ty TNHH Minh An - Chi nhánh Cầu Giấy", "Minh An Cầu Giấy"),
        ("Công ty TNHH Việt - Nhật", "Viet Nhat"),
    ],
)
def test_brand_match_positive(registered: str, place: str) -> None:
    assert brand_match(registered, place) is True
    assert brand_match(place, registered) is True


@pytest.mark.parametrize(
    ("registered", "place"),
    [
        # Empty / invalid / non-string
        ("", ""),
        ("Công ty TNHH Minh An", ""),
        (None, "Minh An"),
        # Too short or numeric-only cores
        ("Công ty TNHH ABC", "ABC"),
        ("Công ty TNHH AB", "AB"),
        ("Công ty TNHH 1234", "1234"),
        ("Công ty TNHH MTV", "MTV"),
        # Generic names
        ("Công ty TNHH Thương mại và Dịch vụ", "Thương mại và Dịch vụ"),
        ("Công ty TNHH Xây dựng và Phát triển Hà Nội", "Xây dựng Hà Nội"),
        ("Cửa hàng tạp hóa", "Cửa hàng tạp hóa"),
        ("Quán cà phê", "Cafe"),
        ("Nhà thuốc", "Pharmacy"),
        ("Ngân hàng", "Bank"),
        ("Công ty TNHH Việt Nam", "Việt Nam"),
        # Different branches or branch vs unbranched / different branch type
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "MB - CN Đống Đa"),
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "MB Đống Đa"),
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "MB"),
        ("Ngân hàng TMCP Việt Nam Thịnh Vượng - PGD Láng Hạ", "VPBank - CN Láng Hạ"),
        ("Ngân hàng TMCP Ngoại thương Việt Nam - Chi nhánh Ba Đình", "Vietcombank ATM Ba Đình"),
        ("Công ty TNHH Minh An - Chi nhánh Cầu Giấy", "Minh An - CN Đống Đa"),
        ("Công ty TNHH Minh An - Chi nhánh Cầu Giấy", "Minh An"),
        ("Công ty TNHH Minh An", "Minh An Cầu Giấy"),
        ("Chi nhánh số 1 - Công ty TNHH Minh An", "Minh An - CN 2"),
        # Substring-only matches and extra distinctive words
        ("Công ty TNHH Minh An", "Minh"),
        ("Công ty Cổ phần Thế Giới Di Động", "Thế Giới"),
        ("Công ty TNHH An Phát", "An Phát Land"),
        ("Công ty TNHH Sao Việt", "Sao Việt Hưng"),
        ("Ngân hàng TMCP Quân đội", "MBS"),
        ("Ngân hàng TMCP Quân đội", "MB Life"),
        ("Ngân hàng TMCP Đầu tư và Phát triển Việt Nam", "BIDV Insurance"),
        ("Ngân hàng TMCP Ngoại thương Việt Nam", "Vietcombank Tower"),
        # Distinct banks & non-bank entities colliding with bank aliases
        ("Ngân hàng TMCP Sài Gòn Thương Tín", "SCB"),
        ("Ngân hàng TMCP Quân đội - Chi nhánh Cầu Giấy", "VPBank - CN Cầu Giấy"),
        ("Công ty TNHH MB", "MB"),
        ("Công ty TNHH MB", "Ngân hàng TMCP Quân đội"),
        ("Công ty TNHH Thương mại và Dịch vụ VPBank", "VPBank"),
    ],
)
def test_brand_match_negative(registered: Any, place: Any) -> None:
    assert brand_match(registered, place) is False
