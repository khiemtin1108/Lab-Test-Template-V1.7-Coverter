# -*- coding: utf-8 -*-
"""
shared_functions.py
Chứa các hàm/biến dùng chung để tránh import vòng lặp.
"""
from GetUserFullNameByNTID import get_full_name as _get_full_name

# Biến global lưu test_type, được set từ GUI
_test_type = "SW Test"

def get_full_name(ntid):
    return _get_full_name(ntid)

def set_test_type(value):
    global _test_type
    _test_type = value

def get_test_type():
    return _test_type
