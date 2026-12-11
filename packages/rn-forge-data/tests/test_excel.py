"""Tests for rn_forge.data.excel."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("openpyxl")
import rn_forge.data.excel as excel_module
from openpyxl import Workbook
from openpyxl.styles import Font
from rn_forge.commons.testing import raise_
from rn_forge.data.excel import (
    CellFormat,
    ExcelUtils,
    WorkbookTemplate,
)

# ---------------------------------------------------------------------------
# CellFormat
# ---------------------------------------------------------------------------


class TestCellFormat:
    def test_default_all_none(self):
        fmt = CellFormat()
        assert fmt.font is None
        assert fmt.fill is None
        assert fmt.border is None
        assert fmt.number_format is None
        assert fmt.alignment is None
        assert fmt.protection is None

    def test_set_number_format(self):
        fmt = CellFormat(number_format="0.00%")
        assert fmt.number_format == "0.00%"

    def test_set_font(self):
        font = Font(bold=True)
        fmt = CellFormat(font=font)
        assert fmt.font is font

    def test_dataclass_mixin_as_dict(self):
        fmt = CellFormat(number_format="0.00%")
        d = fmt.as_dict()
        assert d["number_format"] == "0.00%"

    def test_format_constants_are_cell_formats(self):
        assert isinstance(ExcelUtils.FORMAT_CURRENCY, CellFormat)
        assert isinstance(ExcelUtils.FORMAT_DATE, CellFormat)
        assert isinstance(ExcelUtils.FORMAT_PERCENTAGE, CellFormat)

    def test_format_constants_have_number_format(self):
        assert ExcelUtils.FORMAT_DATE.number_format == "mm/dd/yy;@"
        assert ExcelUtils.FORMAT_PERCENTAGE.number_format == "0.00%"
        assert "$" in ExcelUtils.FORMAT_CURRENCY.number_format


# ---------------------------------------------------------------------------
# WorkbookTemplate
# ---------------------------------------------------------------------------


class TestWorkbookTemplate:
    def test_basic_construction(self):
        tmpl = WorkbookTemplate(name="Sheet1", columns=["A", "B", "C"])
        assert tmpl.name == "Sheet1"
        assert tmpl.columns == ["A", "B", "C"]
        assert tmpl.row_format is None
        assert tmpl.column_formats == {}

    def test_with_formats(self):
        fmt = CellFormat(number_format="0.00%")
        tmpl = WorkbookTemplate(
            name="Data",
            columns=["Name", "Value"],
            row_format=fmt,
            column_formats={2: ExcelUtils.FORMAT_PERCENTAGE},
        )
        assert tmpl.row_format is fmt
        assert tmpl.column_formats[2] is ExcelUtils.FORMAT_PERCENTAGE

    def test_column_formats_default_is_isolated(self):
        t1 = WorkbookTemplate(name="A", columns=[])
        t2 = WorkbookTemplate(name="B", columns=[])
        t1.column_formats[1] = CellFormat()
        assert 1 not in t2.column_formats


# ---------------------------------------------------------------------------
# ExcelUtils — workbook I/O
# ---------------------------------------------------------------------------


class TestWorkbookIO:
    def test_new_workbook(self):
        wb = ExcelUtils.new_workbook()
        assert wb is not None
        assert len(wb.sheetnames) == 1

    def test_new_workbook_write_only(self):
        wb = ExcelUtils.new_workbook(write_only=True)
        assert wb.write_only is True

    def test_write_and_load_file(self, tmp_path: Path):
        wb = Workbook()
        ws = wb.active
        ws.append(["name", "value"])
        ws.append(["alpha", 1])
        path = ExcelUtils.write_workbook(wb, tmp_path / "test.xlsx")
        assert path.exists()
        assert path.suffix == ".xlsx"
        wb2 = ExcelUtils.load_workbook(path)
        assert wb2.active["A1"].value == "name"

    def test_write_workbook_returns_path(self, tmp_path: Path):
        wb = Workbook()
        result = ExcelUtils.write_workbook(wb, tmp_path / "out.xlsx")
        assert isinstance(result, Path)

    def test_write_workbook_bytes(self):
        wb = Workbook()
        buf = ExcelUtils.write_workbook_bytes(wb)
        assert isinstance(buf, BytesIO)
        assert buf.tell() > 0

    def test_load_from_bytes(self, tmp_path: Path):
        wb = Workbook()
        wb.active.append(["x", "y"])
        buf = ExcelUtils.write_workbook_bytes(wb)
        buf.seek(0)
        wb2 = ExcelUtils.load_workbook(buf)
        assert wb2.active["A1"].value == "x"

    def test_write_creates_parent_dirs(self, tmp_path: Path):
        wb = Workbook()
        path = ExcelUtils.write_workbook(wb, tmp_path / "sub" / "dir" / "out.xlsx")
        assert path.exists()

    def test_load_workbook_error_propagates(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(
            excel_module.openpyxl,
            "load_workbook",
            lambda *a, **k: raise_(OSError("bad workbook")),
        )
        with pytest.raises(OSError, match="bad workbook"):
            ExcelUtils.load_workbook("bad.xlsx")

    def test_write_workbook_error_propagates(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        wb = Workbook()
        monkeypatch.setattr(wb, "save", lambda *a, **k: raise_(OSError("write failed")))
        with pytest.raises(OSError, match="write failed"):
            ExcelUtils.write_workbook(wb, tmp_path / "out.xlsx")

    def test_write_workbook_bytes_error_propagates(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        wb = Workbook()
        monkeypatch.setattr(
            wb, "save", lambda *a, **k: raise_(OSError("buffer failed"))
        )
        with pytest.raises(OSError, match="buffer failed"):
            ExcelUtils.write_workbook_bytes(wb)


# ---------------------------------------------------------------------------
# ExcelUtils — format_row
# ---------------------------------------------------------------------------


class TestFormatRow:
    def test_applies_number_format(self):
        wb = Workbook()
        ws = wb.active
        ws.append([1.5, 0.25])
        row = next(iter(ws.iter_rows()))
        fmt = CellFormat(number_format="0.00%")
        ExcelUtils.format_row(row, row_format=fmt)
        for cell in row:
            assert cell.number_format == "0.00%"

    def test_column_format_overrides_row_format(self):
        wb = Workbook()
        ws = wb.active
        ws.append([1, 2, 3])
        row = next(iter(ws.iter_rows()))
        row_fmt = CellFormat(number_format="0.00")
        col_fmt = CellFormat(number_format="0.00%")
        ExcelUtils.format_row(row, row_format=row_fmt, column_formats={2: col_fmt})
        assert row[0].number_format == "0.00"  # row format
        assert row[1].number_format == "0.00%"  # column override
        assert row[2].number_format == "0.00"  # row format

    def test_none_row_format_leaves_cells_unchanged(self):
        wb = Workbook()
        ws = wb.active
        ws.append([1])
        row = next(iter(ws.iter_rows()))
        original = row[0].number_format
        ExcelUtils.format_row(row, row_format=None)
        assert row[0].number_format == original

    def test_none_column_formats_defaults_to_empty(self):
        wb = Workbook()
        ws = wb.active
        ws.append([1])
        row = next(iter(ws.iter_rows()))
        # Should not raise
        ExcelUtils.format_row(row, row_format=None, column_formats=None)

    def test_applies_font(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["hello"])
        row = next(iter(ws.iter_rows()))
        fmt = CellFormat(font=Font(bold=True))
        ExcelUtils.format_row(row, row_format=fmt)
        assert row[0].font.bold is True


# ---------------------------------------------------------------------------
# ExcelUtils — column_letter
# ---------------------------------------------------------------------------


class TestColumnLetter:
    @pytest.mark.parametrize(
        "number, expected",
        [
            (1, "A"),
            (26, "Z"),
            (27, "AA"),
            (28, "AB"),
            (52, "AZ"),
            (53, "BA"),
            (702, "ZZ"),
            (703, "AAA"),
        ],
    )
    def test_conversion(self, number, expected):
        assert ExcelUtils.column_letter(number) == expected


# ---------------------------------------------------------------------------
# ExcelUtils — table management
# ---------------------------------------------------------------------------


class TestTableManagement:
    def test_add_table(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["Name", "Value"])
        ws.append(["alpha", 1])
        ExcelUtils.add_table(
            ws, "MyTable", "A1:B2", "TableStyleMedium9", show_row_stripes=True
        )
        assert "MyTable" in ws.tables

    def test_resize_table(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["Name", "Value"])
        ws.append(["alpha", 1])
        ws.append(["beta", 2])
        ExcelUtils.add_table(ws, "Data", "A1:B2", "TableStyleMedium9")
        ExcelUtils.resize_table(ws, "Data")
        assert ws.tables["Data"].ref == "A1:B3"

    def test_resize_table_expands_to_all_rows(self):
        wb = Workbook()
        ws = wb.active
        for i in range(5):
            ws.append([f"r{i}a", f"r{i}b"])
        ExcelUtils.add_table(ws, "Grow", "A1:B2", "TableStyleMedium9")
        ExcelUtils.resize_table(ws, "Grow")
        assert ws.tables["Grow"].ref == "A1:B5"

    def test_resize_table_with_merged_cell_raises(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["Name"])
        ws.append(["alpha"])
        ws.append(["beta"])
        ws.merge_cells("A2:A3")
        ExcelUtils.add_table(ws, "Merged", "A1:A2", "TableStyleMedium9")
        with pytest.raises(TypeError, match="MergedCell"):
            ExcelUtils.resize_table(ws, "Merged")


# ---------------------------------------------------------------------------
# ExcelUtils — auto_adjust_column_width
# ---------------------------------------------------------------------------


class TestAddListValidation:
    @staticmethod
    def _round_trip(wb: Workbook) -> Any:
        buf = ExcelUtils.write_workbook_bytes(wb)
        buf.seek(0)
        return ExcelUtils.load_workbook(buf).active

    def test_round_trip_inline_list(self):
        wb = ExcelUtils.new_workbook()
        ExcelUtils.add_list_validation(wb.active, "C2:C10", ["Reported", "To validate"])
        validations = self._round_trip(wb).data_validations.dataValidation
        assert len(validations) == 1
        validation = validations[0]
        assert validation.type == "list"
        assert str(validation.sqref) == "C2:C10"
        assert validation.formula1 == '"Reported,To validate"'
        assert validation.allow_blank
        assert validation.showErrorMessage

    def test_round_trip_options(self):
        wb = ExcelUtils.new_workbook()
        ExcelUtils.add_list_validation(
            wb.active,
            "C2:C10",
            ["Reported"],
            allow_blank=False,
            error_message="Pick a status",
        )
        validation = self._round_trip(wb).data_validations.dataValidation[0]
        assert not validation.allow_blank
        assert validation.error == "Pick a status"

    @pytest.mark.parametrize(
        "values",
        [[], ["a,b"], ['say "hi"'], ["x" * 128, "y" * 128]],
    )
    def test_rejects_bad_values(self, values: list[str]):
        sheet = ExcelUtils.new_workbook().active
        with pytest.raises(ValueError):
            ExcelUtils.add_list_validation(sheet, "A1:A5", values)
        assert not sheet.data_validations.dataValidation

    def test_accepts_exactly_255_characters(self):
        sheet = ExcelUtils.new_workbook().active
        ExcelUtils.add_list_validation(sheet, "A1:A5", ["x" * 127, "y" * 127])
        assert len(sheet.data_validations.dataValidation) == 1


class TestAutoAdjustColumnWidth:
    def test_sets_column_widths(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["short", "a much longer value here"])
        ExcelUtils.auto_adjust_column_width(ws)
        width_a = ws.column_dimensions["A"].width
        width_b = ws.column_dimensions["B"].width
        assert width_b > width_a

    def test_handles_none_cell_values(self):
        wb = Workbook()
        ws = wb.active
        ws.append([None, "hello", None])
        # Should not raise
        ExcelUtils.auto_adjust_column_width(ws)

    def test_skips_column_when_first_cell_is_merged(self):
        wb = Workbook()
        ws = wb.active
        ws["A1"] = "top"
        ws["B1"] = "header"
        ws["B2"] = "value"
        ws.merge_cells("B1:B2")
        ExcelUtils.auto_adjust_column_width(ws)


# Coverage ROI notes:
# - openpyxl internals (table style serialization, cell object implementations)
#   are exercised via public behavior rather than mocked exhaustively.


class TestWriteXlsx:
    def test_round_trip_preserves_values_and_sheet_title(self):
        import datetime

        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["name", "count", "ratio", "due", "note"])
        dataset.append(["alice", 3, 1.25, datetime.date(2026, 1, 31), None])
        dataset.append(["bob", 0, 0.5, datetime.date(2026, 2, 1), "ready"])

        workbook = ExcelUtils.load_workbook(
            BytesIO(excel_module.write_xlsx(dataset, sheet_title="Report"))
        )
        sheet = workbook.active
        assert sheet.title == "Report"
        assert [cell.value for cell in sheet[1]] == [
            "name",
            "count",
            "ratio",
            "due",
            "note",
        ]
        assert list(sheet.iter_rows(min_row=2, values_only=True)) == [
            ("alice", 3, 1.25, datetime.datetime(2026, 1, 31), None),
            ("bob", 0, 0.5, datetime.datetime(2026, 2, 1), "ready"),
        ]

    def test_round_trip_without_headers(self):
        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset()
        dataset.append(["alice", 1])
        dataset.append(["bob", 2])

        sheet = ExcelUtils.load_workbook(
            BytesIO(excel_module.write_xlsx(dataset))
        ).active

        assert list(sheet.iter_rows(values_only=True)) == [("alice", 1), ("bob", 2)]

    def test_formats_apply_to_every_row(self):
        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["name", "amount"])
        dataset.append(["alice", 1.25])
        dataset.append(["bob", 2.5])
        dataset.append(["cara", 3.75])

        sheet = ExcelUtils.load_workbook(
            BytesIO(excel_module.write_xlsx(dataset, column_formats={"amount": "0.00"}))
        ).active

        for row in range(2, 5):
            assert sheet.cell(row, 1).number_format == "General"
            assert sheet.cell(row, 2).number_format == "0.00"

    def test_unknown_columns_error_lists_all_sorted(self):
        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["known"])

        with pytest.raises(KeyError, match=r"\['alpha', 'zeta'\]"):
            excel_module.write_xlsx(dataset, column_formats={"zeta": "0", "alpha": "0"})

    def test_unknown_column_with_rows_raises(self):
        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["known"])
        dataset.append([1])

        with pytest.raises(KeyError, match="unknown columns"):
            excel_module.write_xlsx(dataset, column_formats={"missing": "0"})

    def test_writes_headers_rows_and_formats(self):
        import datetime

        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["name", "due", "total"])
        dataset.append(["alice", datetime.date(2026, 1, 31), 42.5])

        payload = excel_module.write_xlsx(
            dataset, column_formats={"due": "yyyy-mm-dd", "total": "#,##0.00"}
        )

        sheet = ExcelUtils.load_workbook(BytesIO(payload)).active
        assert [c.value for c in sheet[1]] == ["name", "due", "total"]
        assert sheet["A2"].value == "alice"
        assert sheet["B2"].number_format == "yyyy-mm-dd"
        assert sheet["C2"].number_format == "#,##0.00"
        assert sheet["A2"].number_format == "General"

    def test_unknown_column_raises(self):
        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["a"])
        with pytest.raises(KeyError):
            excel_module.write_xlsx(dataset, column_formats={"b": "0"})

    def test_the_sheet_declares_its_dimension(self):
        from zipfile import ZipFile

        tablib = pytest.importorskip("tablib")

        def sheet_xml(dataset: Any) -> str:
            with ZipFile(BytesIO(excel_module.write_xlsx(dataset))) as archive:
                return archive.read("xl/worksheets/sheet1.xml").decode()

        with_headers = tablib.Dataset(headers=["a", "b"])
        without_headers = tablib.Dataset()
        for row in ([1, 2], [3, 4], [5, 6]):
            with_headers.append(row)
            without_headers.append(row)

        assert '<dimension ref="A1:B4" />' in sheet_xml(with_headers)
        assert '<dimension ref="A1:B3" />' in sheet_xml(without_headers)

    def test_round_trip_keeps_values_and_formats(self):
        import datetime

        tablib = pytest.importorskip("tablib")
        dataset = tablib.Dataset(headers=["n", "s", "x", "f", "d", "b"])
        dataset.append([7, "text", None, 2.5, datetime.date(2026, 3, 4), True])

        payload = excel_module.write_xlsx(dataset, column_formats={"f": "0.00"})

        workbook = ExcelUtils.load_workbook(BytesIO(payload), read_only=True)
        try:
            sheet = workbook.active
            assert sheet is not None
            rows = list(sheet.iter_rows(min_row=2))
            assert [cell.value for cell in rows[0]] == [
                7,
                "text",
                None,
                2.5,
                datetime.datetime(2026, 3, 4),
                True,
            ]
            assert rows[0][3].number_format == "0.00"
            assert rows[0][1].number_format == "General"
            assert rows[0][0].number_format == "General"
        finally:
            workbook.close()

    def test_an_empty_dataset_writes_a_valid_file(self):
        tablib = pytest.importorskip("tablib")

        payload = excel_module.write_xlsx(tablib.Dataset())

        workbook = ExcelUtils.load_workbook(BytesIO(payload))
        try:
            assert workbook.active is not None
        finally:
            workbook.close()
