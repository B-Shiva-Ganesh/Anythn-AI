import os
import csv
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from tools.safety_guard import safety_guard

class DocumentProcessor:
    @staticmethod
    def read_document(file_path: str) -> Dict[str, Any]:
        """Reads and extracts text from PDF, DOCX, XLSX, CSV, PPTX, or text files."""
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}

        ext = path.suffix.lower()
        extracted_text = ""
        meta = {"filename": path.name, "extension": ext, "size_bytes": path.stat().st_size}

        try:
            if ext in {".txt", ".md", ".py", ".json", ".js", ".html", ".css", ".xml", ".yaml", ".yml", ".bat", ".ps1", ".ini", ".cfg", ".log"}:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    extracted_text = f.read()

            elif ext == ".pdf":
                import pypdf
                reader = pypdf.PdfReader(str(path))
                meta["page_count"] = len(reader.pages)
                pages_text = []
                for idx, page in enumerate(reader.pages):
                    t = page.extract_text() or ""
                    pages_text.append(f"--- Page {idx+1} ---\n{t}")
                extracted_text = "\n\n".join(pages_text)

            elif ext == ".docx":
                import docx
                doc = docx.Document(str(path))
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                for table in doc.tables:
                    for row in table.rows:
                        row_text = " | ".join([cell.text.strip() for cell in row.cells])
                        paragraphs.append(row_text)
                extracted_text = "\n".join(paragraphs)

            elif ext in {".xlsx", ".xls"}:
                import openpyxl
                wb = openpyxl.load_workbook(str(path), data_only=True)
                sheets_text = []
                for sheetname in wb.sheetnames:
                    ws = wb[sheetname]
                    rows = []
                    for row in ws.iter_rows(values_only=True):
                        row_vals = [str(val) if val is not None else "" for val in row]
                        if any(row_vals):
                            rows.append(" | ".join(row_vals))
                    sheets_text.append(f"--- Sheet: {sheetname} ---\n" + "\n".join(rows))
                extracted_text = "\n\n".join(sheets_text)

            elif ext == ".csv":
                rows = []
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    reader = csv.reader(f)
                    for row in reader:
                        rows.append(" | ".join(row))
                extracted_text = "\n".join(rows)

            elif ext == ".pptx":
                import pptx
                prs = pptx.Presentation(str(path))
                meta["slide_count"] = len(prs.slides)
                slides_text = []
                for idx, slide in enumerate(prs.slides):
                    text_runs = []
                    for shape in slide.shapes:
                        if shape.has_text_frame:
                            for p in shape.text_frame.paragraphs:
                                if p.text.strip():
                                    text_runs.append(p.text.strip())
                    slides_text.append(f"--- Slide {idx+1} ---\n" + "\n".join(text_runs))
                extracted_text = "\n\n".join(slides_text)

            elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
                from PIL import Image
                with Image.open(path) as img:
                    meta["image_dimensions"] = f"{img.width}x{img.height}"
                    meta["image_format"] = img.format
                extracted_text = f"[Image File: {path.name}, Format: {meta.get('image_format')}, Dimensions: {meta.get('image_dimensions')}]"

            else:
                return {"success": False, "error": f"Unsupported file extension: {ext}"}

            safe_text = safety_guard.sanitize_untrusted_text(extracted_text, source="document")

            return {
                "success": True,
                "meta": meta,
                "content": safe_text,
                "length_chars": len(extracted_text)
            }
        except Exception as e:
            return {"success": False, "error": f"Failed reading {path.name}: {str(e)}"}

    @staticmethod
    def create_document(file_path: str, content: str) -> Dict[str, Any]:
        """Creates or writes a file (.txt, .md, .py, .docx, .html, etc.)."""
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ext = path.suffix.lower()

        try:
            if ext == ".docx":
                import docx
                doc = docx.Document()
                for line in content.split("\n"):
                    if line.startswith("# "):
                        doc.add_heading(line[2:], level=1)
                    elif line.startswith("## "):
                        doc.add_heading(line[3:], level=2)
                    elif line.startswith("### "):
                        doc.add_heading(line[4:], level=3)
                    elif line.startswith("- "):
                        doc.add_paragraph(line[2:], style='List Bullet')
                    else:
                        doc.add_paragraph(line)
                doc.save(str(path))
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

            return {
                "success": True,
                "path": str(path),
                "size_bytes": path.stat().st_size
            }
        except Exception as e:
            return {"success": False, "error": f"Failed writing document: {str(e)}"}

    @staticmethod
    def generate_spreadsheet(file_path: str, sheets_data: Any, title: str = "") -> Dict[str, Any]:
        """Creates a formatted workbook from sheets with name, headers, and rows."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.suffix.lower() == ".xlsx":
            path = path.with_suffix(".xlsx")

        try:
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            wb.properties.title = title or path.stem
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
            if isinstance(sheets_data, dict):
                sheets = [sheets_data]
            else:
                sheets = list(sheets_data or [])
            if not sheets:
                return {"success": False, "error": "Provide at least one sheet with headers and rows."}

            total_rows = 0
            for index, spec in enumerate(sheets, start=1):
                if not isinstance(spec, dict):
                    return {"success": False, "error": "Each sheet must be an object with name, headers, and rows."}
                raw_name = str(spec.get("name") or spec.get("sheet_name") or f"Sheet{index}")
                sheet_name = re.sub(r"[\\/*?:\[\]]", "_", raw_name).strip()[:31] or f"Sheet{index}"
                ws = wb.create_sheet(title=sheet_name)
                headers = list(spec.get("headers") or [])
                rows = list(spec.get("rows") or [])
                if headers:
                    ws.append(headers)
                    for cell in ws[1]:
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = Alignment(horizontal="center")
                for row in rows:
                    ws.append(list(row) if isinstance(row, (list, tuple)) else [row])
                total_rows += len(rows)
                for col in ws.columns:
                    max_len = max((len(str(cell.value or "")) for cell in col), default=0)
                    col_letter = col[0].column_letter
                    ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 60)

            wb.save(str(path))
            return {
                "success": True,
                "path": str(path),
                "sheets_written": len(sheets),
                "rows_written": total_rows,
                "size_bytes": path.stat().st_size
            }
        except Exception as e:
            return {"success": False, "error": f"Failed generating spreadsheet: {str(e)}"}

    @staticmethod
    def generate_presentation(file_path: str, slides_data: List[Dict[str, Any]], title: str = "Presentation") -> Dict[str, Any]:
        """Creates a formatted PowerPoint presentation (.pptx)."""
        import pptx

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.suffix.lower() == ".pptx":
            path = path.with_suffix(".pptx")

        try:
            prs = pptx.Presentation()

            # Slide 1: Title Slide
            title_slide_layout = prs.slide_layouts[0]
            slide1 = prs.slides.add_slide(title_slide_layout)
            slide1.shapes.title.text = title or "Presentation"
            slide1.placeholders[1].text = "Created by JARVIS"

            # Additional content slides
            content_layout = prs.slide_layouts[1]
            for s in slides_data or []:
                slide = prs.slides.add_slide(content_layout)
                slide.shapes.title.text = s.get("title", "Untitled Slide")
                tf = slide.placeholders[1].text_frame
                bullets = s.get("bullets", []) or ([s.get("content", "")] if s.get("content") else [])
                if bullets:
                    tf.text = bullets[0]
                    for b in bullets[1:]:
                        p = tf.add_paragraph()
                        p.text = b

            prs.save(str(path))
            return {
                "success": True,
                "path": str(path),
                "slides_count": len(prs.slides),
                "size_bytes": path.stat().st_size
            }
        except Exception as e:
            return {"success": False, "error": f"Failed generating presentation: {str(e)}"}

    @staticmethod
    def generate_report(file_path: str, title: str, sections: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Creates a structured Word report from titled sections."""
        path = Path(file_path)
        if not path.suffix.lower() == ".docx":
            path = path.with_suffix(".docx")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            import docx
            document = docx.Document()
            document.add_heading(title or "Report", level=0)
            for section in sections or []:
                if isinstance(section, str):
                    document.add_paragraph(section)
                    continue
                heading = str(section.get("title") or "Section")
                document.add_heading(heading, level=1)
                content = section.get("content", "")
                if isinstance(content, list):
                    for item in content:
                        document.add_paragraph(str(item), style="List Bullet")
                else:
                    for paragraph in str(content).split("\n"):
                        if paragraph.strip():
                            document.add_paragraph(paragraph)
            document.save(str(path))
            return {"success": True, "path": str(path), "sections_written": len(sections or []), "size_bytes": path.stat().st_size}
        except Exception as e:
            return {"success": False, "error": f"Failed generating report: {str(e)}"}

doc_processor = DocumentProcessor()
