# -*- coding: utf-8 -*-
"""转换模式枚举（对应 Java ConversionMode）。"""
from enum import Enum


class ConversionMode(Enum):
    CONVERT = "convert"
    EXTRACT_AUDIO = "extract_audio"
    MUX = "mux"