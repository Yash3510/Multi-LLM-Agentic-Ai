"""The little of pypdfium2 that 4CE calls. The package ships no types."""

import ctypes
from pathlib import Path

class PdfiumError(RuntimeError): ...

class PdfTextPage:
    def count_chars(self) -> int: ...
    def get_charbox(self, index: int) -> tuple[float, float, float, float]: ...

class PdfPage:
    def get_size(self) -> tuple[float, float]: ...
    def get_textpage(self) -> PdfTextPage: ...

class PdfDocument:
    def __init__(self, input: Path) -> None: ...
    def __len__(self) -> int: ...
    def __getitem__(self, index: int) -> PdfPage: ...

class raw:  # the C functions, a module of their own at run time
    @staticmethod
    def FPDFText_GetUnicode(text_page: PdfTextPage, index: int) -> int: ...
    @staticmethod
    def FPDF_PageToDevice(
        page: PdfPage,
        start_x: int,
        start_y: int,
        size_x: int,
        size_y: int,
        rotate: int,
        page_x: float,
        page_y: float,
        device_x: ctypes.c_int,
        device_y: ctypes.c_int,
    ) -> int: ...
