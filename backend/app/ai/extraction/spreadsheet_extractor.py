"""CSV and Excel (.xlsx) extractor preserving sheet names, headers, and row ranges."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List

from app.ai.extraction.pdf_extractor import DocumentExtractionError
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

logger = logging.getLogger(__name__)

ROWS_PER_BLOCK = 25


def _format_dataframe_blocks(df: Any, *, sheet_name: str, rows_per_block: int = ROWS_PER_BLOCK) -> List[Dict[str, Any]]:
    """Convert a pandas DataFrame into header-repeating text blocks with row ranges."""
    clean_df = df.dropna(how="all")
    if clean_df.empty:
        return []

    headers = [str(col).strip() for col in clean_df.columns]
    header_line = " | ".join(headers)
    blocks: List[Dict[str, Any]] = []

    total_rows = len(clean_df)
    for start in range(0, total_rows, rows_per_block):
        end = min(total_rows, start + rows_per_block)
        chunk_df = clean_df.iloc[start:end]
        lines = [f"[Sheet: {sheet_name} | Rows {start + 1}-{end}]", f"Columns: {header_line}"]
        for offset, (_, row) in enumerate(chunk_df.iterrows(), start=1):
            row_idx = start + offset
            pairs = []
            for col in headers:
                val = row[col]
                val_str = "" if val is None else str(val).strip()
                if val_str and val_str.lower() != "nan":
                    pairs.append(f"{col}: {val_str}")
            if pairs:
                lines.append(f"Row {row_idx}: " + " | ".join(pairs))
        if len(lines) > 2:
            blocks.append(
                {
                    "sheet_name": sheet_name,
                    "row_range": f"{start + 1}-{end}",
                    "text": "\n".join(lines),
                }
            )
    return blocks


def extract_spreadsheet(
    file_bytes: bytes,
    *,
    file_type: str = "csv",
    rows_per_block: int = ROWS_PER_BLOCK,
) -> Dict[str, Any]:
    """Extract structured blocks from CSV or XLSX files preserving sheet/row metadata."""
    if not file_bytes:
        raise DocumentExtractionError("Spreadsheet file is empty.")

    try:
        import pandas as pd
    except ImportError as exc:
        raise DocumentExtractionError(
            "pandas is not installed. Install it with: pip install pandas openpyxl"
        ) from exc

    kind = file_type.lower().lstrip(".")
    blocks: List[Dict[str, Any]] = []

    if kind == "csv":
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
        except Exception as exc:
            logger.warning("CSV parsing failed (%s).", type(exc).__name__)
            raise DocumentExtractionError("Unable to parse CSV file. Verify formatting and encoding.") from exc
        blocks = _format_dataframe_blocks(df, sheet_name="CSV", rows_per_block=rows_per_block)
        method = "pandas_csv"
    elif kind in ("xlsx", "xls"):
        try:
            excel = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
            for sheet_name in excel.sheet_names:
                df = pd.read_excel(excel, sheet_name=sheet_name, dtype=str, keep_default_na=False)
                blocks.extend(
                    _format_dataframe_blocks(df, sheet_name=str(sheet_name), rows_per_block=rows_per_block)
                )
        except Exception as exc:
            logger.warning("Excel parsing failed (%s).", type(exc).__name__)
            raise DocumentExtractionError("Unable to parse Excel (.xlsx) file. The file may be corrupted.") from exc
        method = "pandas_openpyxl"
    else:
        raise DocumentExtractionError(f"Unsupported spreadsheet format '{file_type}'.")

    if not blocks:
        raise DocumentExtractionError("Spreadsheet contains no readable rows or cells.")

    pages = [
        PageContent(page=idx, text=blk["text"], ocr_used=False)
        for idx, blk in enumerate(blocks, start=1)
    ]
    extracted = ExtractedDocument(
        pages=pages,
        total_pages=len(pages),
        ocr_used=False,
        extraction_method=method,
        warnings=[],
    )
    return {
        "extracted": extracted,
        "blocks": blocks,
    }
