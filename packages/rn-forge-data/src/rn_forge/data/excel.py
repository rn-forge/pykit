"""Excel workbook, formatting, and tabular export helpers built on ``openpyxl``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from rn_forge.commons.lang.dataclasses import DataclassMixin
from rn_forge.commons.logging import AppLogger

if TYPE_CHECKING:
    import tablib

__all__ = [
    "CellFormat",
    "ExcelUtils",
    "WorkbookTemplate",
    "write_xlsx",
]

_LOGGER = AppLogger.get_logger(__name__)


# ---------------------------------------------------------------------------
# CellFormat — cell formatting dataclass
# ---------------------------------------------------------------------------


@dataclass
class CellFormat(DataclassMixin):
    """Cell formatting attributes applied via :meth:`ExcelUtils.format_row`.

    All fields are optional; only non-``None`` values are applied to cells.
    """

    font: Font | None = None
    fill: PatternFill | None = None
    border: Border | None = None
    number_format: str | None = None
    alignment: Alignment | None = None
    protection: Protection | None = None


# ---------------------------------------------------------------------------
# WorkbookTemplate — sheet structure config
# ---------------------------------------------------------------------------


@dataclass
class WorkbookTemplate(DataclassMixin):
    """Configuration struct for a worksheet's column layout and default formats.

    Args:
        name: Sheet name.
        columns: Ordered list of column header strings.
        row_format: Default :class:`CellFormat` applied to every data row.
        column_formats: Per-column format overrides keyed by 1-based column index.
    """

    name: str
    columns: list[str]
    row_format: CellFormat | None = None
    column_formats: dict[int, CellFormat] = field(default_factory=dict[int, CellFormat])


# ---------------------------------------------------------------------------
# ExcelUtils — workbook helpers
# ---------------------------------------------------------------------------


class ExcelUtils:
    """Excel workbook operations via ``openpyxl``.

    Requires ``openpyxl`` — install with ``rn-forge-data``.

    Typical workflow::

        wb = ExcelUtils.new_workbook()
        sheet = wb.active
        sheet.title = "Orders"
        sheet.append(["id", "total"])
        sheet.append([1001, 42.50])
        ExcelUtils.write_workbook(wb, "build/orders.xlsx")
    """

    # -- pre-built format constants ----------------------------------------

    FORMAT_CURRENCY: CellFormat = CellFormat(
        number_format='_([$$-en-US]* #,##0.00_);_([$$-en-US]* (#,##0.00);_([$$-en-US]* "-"??_);_(@_)'
    )
    FORMAT_DATE: CellFormat = CellFormat(number_format="mm/dd/yy;@")
    FORMAT_PERCENTAGE: CellFormat = CellFormat(number_format="0.00%")

    # -- workbook I/O ------------------------------------------------------

    @staticmethod
    def new_workbook(write_only: bool = False, iso_dates: bool = False) -> Workbook:
        """Create and return a new blank :class:`~openpyxl.workbook.Workbook`."""
        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.new_workbook | write_only={} | iso_dates={}",
            write_only,
            iso_dates,
        )
        return openpyxl.Workbook(write_only=write_only, iso_dates=iso_dates)

    @staticmethod
    def load_workbook(
        source: str | Path | BytesIO,
        read_only: bool = False,
        keep_vba: bool = False,
        data_only: bool = False,
        keep_links: bool = True,
        rich_text: bool = False,
    ) -> Workbook:
        """Load an existing Excel file from a path or byte stream.

        Args:
            source: File path or :class:`~io.BytesIO` containing the workbook.
            read_only: Open in read-only mode (faster for large files).
            keep_vba: Preserve VBA macros.
            data_only: Return cell values instead of formulae.
            keep_links: Preserve external links.
            rich_text: Preserve rich-text cell content.
        """
        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.load_workbook | source={} | read_only={} | keep_vba={} | data_only={} | keep_links={} | rich_text={}",
            source,
            read_only,
            keep_vba,
            data_only,
            keep_links,
            rich_text,
        )
        try:
            workbook = openpyxl.load_workbook(
                source,
                read_only=read_only,
                keep_vba=keep_vba,
                data_only=data_only,
                keep_links=keep_links,
                rich_text=rich_text,
            )
        except Exception:
            _LOGGER.exception("ExcelUtils.load_workbook failed | source={}", source)  # noqa: PLE1205  # brace-style log format
            raise
        _LOGGER.verbose(
            "ExcelUtils.load_workbook complete | source={} | sheets={}",
            source,
            workbook.sheetnames,
        )
        return workbook

    @staticmethod
    def write_workbook(workbook: Workbook, path: str | Path) -> Path:
        """Save *workbook* to *path*, creating parent directories as needed.

        Returns the resolved :class:`~pathlib.Path` written.
        """
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.write_workbook | path={} | sheets={}",
            target,
            workbook.sheetnames,
        )
        try:
            workbook.save(target)
        except Exception:
            _LOGGER.exception("ExcelUtils.write_workbook failed | path={}", target)  # noqa: PLE1205  # brace-style log format
            raise
        _LOGGER.verbose("ExcelUtils.write_workbook complete | path={}", target)
        return target

    @staticmethod
    def write_workbook_bytes(workbook: Workbook) -> BytesIO:
        """Serialise *workbook* to an in-memory :class:`~io.BytesIO` buffer."""
        target = BytesIO()
        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.write_workbook_bytes | sheets={}",
            workbook.sheetnames,
        )
        try:
            workbook.save(target)
        except Exception:
            _LOGGER.exception("ExcelUtils.write_workbook_bytes failed")
            raise
        _LOGGER.trace(
            "ExcelUtils.write_workbook_bytes complete | bytes={}",
            target.tell(),
        )
        return target

    # -- formatting --------------------------------------------------------

    @staticmethod
    def format_row(
        row: tuple[Any, ...],
        row_format: CellFormat | None = None,
        column_formats: dict[int, CellFormat] | None = None,
    ) -> None:
        """Apply *row_format* and per-column *column_formats* to every cell in *row*.

        Args:
            row: Tuple of ``Cell`` objects as returned by iterating worksheet rows.
            row_format: Format applied to every cell in the row before column overrides.
            column_formats: Mapping of 1-based column index → :class:`CellFormat`.
                Applied after *row_format*, so column-specific values take precedence.
        """
        _column_formats = column_formats or {}
        _LOGGER.trace(
            "ExcelUtils.format_row | cells={} | row_format={} | column_formats={}",
            len(row),
            row_format is not None,
            sorted(_column_formats),
        )
        for cell in row:
            if row_format:
                ExcelUtils._apply_cell_format(cell, row_format)
            col_fmt = _column_formats.get(cell.column) if cell.column else None
            if col_fmt:
                ExcelUtils._apply_cell_format(cell, col_fmt)

    @staticmethod
    def _apply_cell_format(cell: Any, cell_format: CellFormat) -> None:
        """Apply each non-``None`` attribute of *cell_format* onto *cell*."""
        for key, value in vars(cell_format).items():
            if value is not None:
                setattr(cell, key, value)

    # -- table management --------------------------------------------------

    @staticmethod
    def add_table(
        sheet: Worksheet,
        table_name: str,
        cell_range: str,
        style: str,
        show_first_column: bool | None = None,
        show_last_column: bool | None = None,
        show_row_stripes: bool | None = None,
        show_column_stripes: bool | None = None,
    ) -> None:
        """Add a named table to *sheet*.

        Parameters
        ----------
        sheet:
            Target worksheet.
        table_name:
            Unique display name for the table (e.g. ``"SalesData"``).
        cell_range:
            Excel range reference (e.g. ``"A1:D20"``).
        style:
            Table style name (e.g. ``"TableStyleMedium9"``).
        show_first_column / show_last_column / show_row_stripes / show_column_stripes:
            Optional table style flags.
        """
        from openpyxl.worksheet.table import Table, TableStyleInfo

        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.add_table | sheet={} | table_name={} | range={} | style={}",
            sheet.title,
            table_name,
            cell_range,
            style,
        )
        table: Table = Table(displayName=table_name, ref=cell_range)
        table.tableStyleInfo = TableStyleInfo(
            name=style,
            showFirstColumn=show_first_column,
            showLastColumn=show_last_column,
            showRowStripes=show_row_stripes,
            showColumnStripes=show_column_stripes,
        )
        sheet.add_table(table)

    @staticmethod
    def resize_table(sheet: Worksheet, table_name: str) -> None:
        """Resize the named table to span all rows currently in *sheet*.

        Updates the table's ``ref`` to ``A1:<last-column><last-row>``.

        Raises:
            TypeError: If the last cell in the final row is a merged cell (no column letter).
        """
        from openpyxl.cell import Cell

        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.resize_table | sheet={} | table_name={} | max_row={}",
            sheet.title,
            table_name,
            sheet.max_row,
        )
        last_row = sheet[sheet.max_row]
        last_cell = last_row[-1]
        if not isinstance(last_cell, Cell):
            _LOGGER.warning(  # noqa: PLE1205  # brace-style log format
                "ExcelUtils.resize_table: merged cell prevents resize | sheet={} | table_name={} | row={}",
                sheet.title,
                table_name,
                sheet.max_row,
            )
            raise TypeError(
                f"resize_table: last cell in row {sheet.max_row} is a MergedCell "
                "and has no column letter — cannot determine table bounds"
            )
        sheet.tables[table_name].ref = f"A1:{last_cell.column_letter}{sheet.max_row}"
        _LOGGER.trace(
            "ExcelUtils.resize_table complete | table_name={} | ref={}",
            table_name,
            sheet.tables[table_name].ref,
        )

    @staticmethod
    def add_list_validation(
        sheet: Worksheet,
        cell_range: str,
        values: Sequence[str],
        *,
        allow_blank: bool = True,
        error_message: str | None = None,
    ) -> None:
        """Restrict *cell_range* on *sheet* to a fixed list of values.

        Excel shows the cells as a dropdown and rejects any other value.

        Parameters
        ----------
        sheet:
            Target worksheet.
        cell_range:
            Excel range reference (e.g. ``"B2:B100"``).
        values:
            Allowed values. The comma-joined text may be at most 255 characters.
        allow_blank:
            Whether an empty cell is accepted.
        error_message:
            Text of the alert shown for a rejected value.

        Raises:
            ValueError: If *values* is empty, a value contains ``,`` or ``"``,
                or the comma-joined values exceed 255 characters.
        """
        from openpyxl.worksheet.datavalidation import DataValidation

        if not values:
            raise ValueError("add_list_validation: values must not be empty")
        if any("," in value or '"' in value for value in values):
            raise ValueError(
                "add_list_validation: a value must not contain ',' or '\"'"
            )
        joined = ",".join(values)
        if len(joined) > 255:
            raise ValueError(
                f"add_list_validation: joined values are {len(joined)} characters; "
                "the limit is 255"
            )
        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.add_list_validation | sheet={} | range={} | values={}",
            sheet.title,
            cell_range,
            len(values),
        )
        validation = DataValidation(
            type="list",
            formula1=f'"{joined}"',
            allow_blank=allow_blank,
            showErrorMessage=True,
        )
        if error_message is not None:
            validation.error = error_message
        validation.add(cell_range)  # pyright: ignore[reportUnknownMemberType]  # openpyxl stub gap
        sheet.add_data_validation(validation)

    # -- column utilities --------------------------------------------------

    @staticmethod
    def auto_adjust_column_width(sheet: Worksheet) -> None:
        """Set each column's width to fit the longest cell value in that column."""
        from openpyxl.cell import Cell

        _LOGGER.debug(  # noqa: PLE1205  # brace-style log format
            "ExcelUtils.auto_adjust_column_width | sheet={} | columns={}",
            sheet.title,
            sheet.max_column,
        )
        for col_cells in sheet.columns:
            col_list = list(col_cells)
            max_length = 0
            for cell in col_list:
                if cell.value is None:
                    continue
                max_length = max(max_length, len(str(cell.value)))
            first = col_list[0]
            if not isinstance(first, Cell):
                continue
            sheet.column_dimensions[first.column_letter].width = max_length + 1
        _LOGGER.trace(
            "ExcelUtils.auto_adjust_column_width complete | sheet={}",
            sheet.title,
        )

    @staticmethod
    def column_letter(column_number: int) -> str:
        """Convert a 1-based column number to its Excel letter(s).

        Examples: ``1`` → ``"A"``, ``26`` → ``"Z"``, ``27`` → ``"AA"``.
        """
        from openpyxl.utils import get_column_letter

        return get_column_letter(column_number)


def write_xlsx(
    dataset: tablib.Dataset,
    column_formats: Mapping[str, str] | None = None,
    sheet_title: str = "Sheet1",
) -> bytes:
    """Serialise *dataset* to ``.xlsx`` bytes, with per-column number formats.

    Args:
        dataset: Data to write. Its headers form the first row; without headers
            only data rows are written.
        column_formats: Excel number format per header name, for example
            ``{"due": "yyyy-mm-dd", "total": "#,##0.00"}``. Columns not named
            keep the default format.
        sheet_title: Worksheet title.

    Returns:
        The workbook as bytes.

    Raises:
        KeyError: A *column_formats* key is not a dataset header.
    """
    formats = column_formats or {}
    headers = cast("list[str]", dataset.headers or [])  # pyright: ignore[reportUnknownMemberType]  # tablib is untyped
    unknown = sorted(set(formats) - set(headers))
    if unknown:
        raise KeyError(f"column_formats names unknown columns: {unknown}")
    by_index = {headers.index(name): fmt for name, fmt in formats.items()}

    workbook = openpyxl.Workbook(write_only=True)
    sheet = workbook.create_sheet(sheet_title)
    width = len(headers) or dataset.width
    dimension = (
        f"A1:{get_column_letter(max(width, 1))}{max(len(dataset) + bool(headers), 1)}"
    )
    # A write-only sheet has no dimension, so a read-only loader scans the sheet
    # twice to find one; declaring it up front avoids the second scan.
    sheet.calculate_dimension = lambda: dimension  # openpyxl reads this hook by name
    if headers:
        sheet.append(headers)
    for row in cast("Any", dataset):  # tablib is untyped
        if by_index:
            cells: list[Any] = list(row)
            for index, fmt in by_index.items():
                cell = WriteOnlyCell(sheet, value=cells[index])
                cell.number_format = fmt
                cells[index] = cell
            sheet.append(cells)
        else:
            sheet.append(row)
    return ExcelUtils.write_workbook_bytes(workbook).getvalue()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
