import os
import logging
from core.docu_parser import DocumentRAGParser

# Configure logging to show output clearly
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

def test_parser():
    TEST_FILE_PATH = "D:\\web+whatsapp AI Bot\\app\\EJ1172284.pdf" 

    if not TEST_FILE_PATH or not os.path.exists(TEST_FILE_PATH):
        logging.error(f"Please provide a valid file path. Currently set to: '{TEST_FILE_PATH}'")
        return

    filename = os.path.basename(TEST_FILE_PATH)
    
    logging.info(f"Reading file: {filename}")
    try:
        # Read file as bytes to simulate FastAPI's UploadFile.read() behavior
        with open(TEST_FILE_PATH, "rb") as f:
            file_bytes = f.read()

        logging.info("Initializing DocumentRAGParser...")
        parser = DocumentRAGParser()
        
        logging.info("Parsing document bytes in-memory...")
        parsed_text = parser.parse_uploaded_bytes(filename, file_bytes)

        if parsed_text:
            logging.info("========== PARSED DOCUMENT CONTENT ==========\n")
            print(parsed_text)
            print("\n")
            logging.info("=============================================")
            logging.info("Parsing completed successfully!")
        else:
            logging.warning("Parsing completed but no text was extracted.")

    except Exception as e:
        logging.error(f"An error occurred during testing: {e}")

if __name__ == "__main__":
    test_parser()
