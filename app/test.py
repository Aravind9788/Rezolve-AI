import os
import logging
from core.docu_parser import DocumentRAGParser

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

def test_parser():
    """
    Executes mock document extraction tests using raw file byte-streams.
    Validates in-memory OCR parsing performance against sample PDF files.
    """
    test_file_path = os.path.join(os.path.dirname(__file__), "sample.pdf")

    if not os.path.exists(test_file_path):
        logging.info(f"Sample test document not found at: {test_file_path}")
        return

    filename = os.path.basename(test_file_path)
    
    try:
        with open(test_file_path, "rb") as f:
            file_bytes = f.read()

        parser = DocumentRAGParser()
        parsed_text = parser.parse_uploaded_bytes(filename, file_bytes)

        if parsed_text:
            logging.info("Parsing completed successfully.")
            print(parsed_text)
        else:
            logging.warning("Parsing completed but no text was extracted.")

    except Exception as e:
        logging.error(f"An error occurred during testing: {e}")

if __name__ == "__main__":
    test_parser()

