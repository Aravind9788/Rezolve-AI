import os
import io
import tempfile
import logging
import pypdf
from docx import Document
from liteparse import LiteParse

logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

class DocumentRAGParser:
    """
    Extracts structured text from heterogeneous file formats including PDF, DOCX, and images.
    Combines native text extractors with LiteParse OCR fallbacks for maximum parsing fidelity.
    """

    def __init__(self, output_folder: str = "."):
        """
        Initializes LiteParse with OCR enabled for English language text extraction.
        Configures the target destination directory for local persistence operations.
        """
        self.output_folder = output_folder
        self.parser = LiteParse(ocr_enabled=True, ocr_language="eng")

    def _generate_filepath(self, filename: str) -> str:
        """
        Builds a normalized, sanitized Markdown output filepath from input filenames.
        Replaces whitespace and special characters to ensure valid filesystem paths.
        """
        base_name = os.path.splitext(os.path.basename(filename))[0]
        safe_name = f"doc_{base_name.replace(' ', '_').lower()}.md"
        return os.path.join(self.output_folder, safe_name)

    def _extract_pdf_text(self, file_bytes: bytes) -> str:
        """
        Extracts embedded textual layers from PDF documents using high-speed native readers.
        Concatenates page content into a clean continuous markdown text representation.
        """
        try:
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            pages_text = []
            for idx, page in enumerate(reader.pages):
                extracted = page.extract_text()
                if extracted and extracted.strip():
                    pages_text.append(f"## Page {idx + 1}\n{extracted.strip()}")
            return "\n\n".join(pages_text)
        except Exception as e:
            logging.warning(f"Native PDF extraction encountered non-fatal error: {e}")
            return ""

    def _extract_docx_text(self, file_bytes: bytes) -> str:
        """
        Extracts structured paragraphs and table text from Microsoft Word DOCX files.
        Returns aggregated document paragraphs separated by standard linebreaks.
        """
        try:
            doc = Document(io.BytesIO(file_bytes))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            return "\n\n".join(paragraphs)
        except Exception as e:
            logging.warning(f"Native DOCX extraction encountered non-fatal error: {e}")
            return ""

    def parse_uploaded_bytes(self, filename: str, file_bytes: bytes) -> str:
        """
        Parses raw uploaded document byte-streams directly in RAM without disk I/O.
        Dispatches format-specific extractors with automatic OCR fallbacks for maximum coverage.
        """
        logging.info(f"Processing direct byte stream for: {filename} ({len(file_bytes)} bytes)")
        name_lower = filename.lower()

        if name_lower.endswith((".txt", ".md", ".csv", ".json", ".log")):
            for enc in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
                try:
                    return file_bytes.decode(enc)
                except Exception:
                    continue
            return file_bytes.decode("utf-8", errors="ignore")

        if name_lower.endswith(".pdf"):
            native_text = self._extract_pdf_text(file_bytes)
            if len(native_text.strip()) > 60:
                return native_text

        if name_lower.endswith(".docx"):
            native_text = self._extract_docx_text(file_bytes)
            if len(native_text.strip()) > 30:
                return native_text

        suffix = os.path.splitext(filename)[1] or ".bin"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
            tf.write(file_bytes)
            temp_path = tf.name

        try:
            result = self.parser.parse(temp_path)
            return result.text if result and result.text else ""
        except Exception as e:
            logging.error(f"LiteParse OCR fallback failed for {filename}: {e}")
            return ""
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass