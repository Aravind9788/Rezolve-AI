import os
import logging
from liteparse import LiteParse

logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

class DocumentRAGParser:
    """
    A parser class for extracting text from documents and saving them as RAG-ready Markdown files.
    """

    def __init__(self, output_folder: str = "."):
        """
        Initializes the parser with OCR enabled and sets the output directory to the root folder by default.
        """
        self.output_folder = output_folder
        self.parser = LiteParse(ocr_enabled=True, ocr_language="eng")

    def _generate_filepath(self, filename: str) -> str:
        """
        Generates a sanitized Markdown filepath based on the original filename.
        """
        base_name = os.path.splitext(os.path.basename(filename))[0]
        safe_name = f"doc_{base_name.replace(' ', '_').lower()}.md"
        return os.path.join(self.output_folder, safe_name)

    def _save_for_rag(self, original_filename: str, content: str, filepath: str):
        """
        Formats the extracted content with RAG metadata and saves it to the specified filepath.
        """
        if not content or not content.strip():
            logging.warning(f"Skipping {filepath} - no extractable text found.")
            return

        try:
            rag_content = f"---\nsource_file: {original_filename}\nsource_type: uploaded_document\n---\n\n{content.strip()}"
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(rag_content)
            logging.info(f"Persisted: {filepath} | Bytes: {len(rag_content)}")
        except IOError as e:
            logging.error(f"File write error for {filepath}: {e}")

    def parse_document(self, file_path: str):
        """
        Reads a local document file, extracts its text, and saves it as a Markdown file.
        """
        logging.info(f"Processing document via LiteParse: {file_path}")
        if not os.path.exists(file_path):
            logging.error(f"File not found: {file_path}")
            return

        try:
            result = self.parser.parse(file_path)
            filepath = self._generate_filepath(file_path)
            self._save_for_rag(os.path.basename(file_path), result.text, filepath)
        except Exception as e:
            logging.error(f"Critical failure parsing {file_path}: {e}")

    def parse_uploaded_bytes(self, filename: str, file_bytes: bytes) -> str:
        """
        Processes a raw byte stream from an uploaded document and returns the parsed text directly.
        """
        logging.info(f"Processing direct byte stream for: {filename}")
        try:
            result = self.parser.parse(file_bytes)
            return result.text
        except Exception as e:
            logging.error(f"Critical failure parsing uploaded bytes for {filename}: {e}")
            raise e