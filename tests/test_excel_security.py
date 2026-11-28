from io import BytesIO

import pytest
from openpyxl import Workbook
from werkzeug.datastructures import FileStorage

from pms_app.utils.excel_io import validate_workbook_dimensions, validate_xlsx_upload


def _xlsx_file(filename="sample.xlsx"):
    workbook = Workbook()
    workbook.active.append(["date", "work"])
    stream = BytesIO()
    workbook.save(stream)
    stream.seek(0)
    return FileStorage(stream=stream, filename=filename)


def test_xlsx_upload_accepts_valid_workbook():
    assert validate_xlsx_upload(_xlsx_file()) > 0


def test_xlsx_upload_rejects_wrong_extension():
    with pytest.raises(ValueError, match="XLSX"):
        validate_xlsx_upload(_xlsx_file("sample.xls"))


def test_xlsx_upload_rejects_oversized_file():
    with pytest.raises(ValueError, match="۱۰ مگابایت"):
        validate_xlsx_upload(_xlsx_file(), max_bytes=10)


def test_xlsx_upload_rejects_non_zip_payload():
    invalid = FileStorage(stream=BytesIO(b"not an excel file"), filename="bad.xlsx")
    with pytest.raises(ValueError, match="خراب"):
        validate_xlsx_upload(invalid)


def test_workbook_dimensions_reject_too_many_rows():
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.cell(row=10002, column=1, value="too many")
    with pytest.raises(ValueError, match="ردیف یا ستون"):
        validate_workbook_dimensions(workbook)
