import asyncio
import os
import sys
import logging
from urllib.parse import urlparse

# Add current directory to path to import core
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from core.scraper import PureTextRAGScraper

# Setup logging
logging.basicConfig(level=logging.INFO)

class DummyIngestor:
    """
    A mock ingestor that prints the scraped content length to console
    instead of pushing it to a vector database.
    """
    def __init__(self):
        pass

    def process_and_ingest_memory(self, url: str, rag_content: str):
        logging.info(f"Successfully scraped content from {url}. Length: {len(rag_content)} chars.")
        # Data is processed in-memory, no disk writing.

async def main():
    # Provide a default URL for testing, you can change this to your target website
    domain_to_test = "https://example.com/"
    
    print(f"Testing scraper on domain: {domain_to_test}")
    print("Outputs will be kept in-memory and printed to console (no files will be written).")
    
    dummy_ingestor = DummyIngestor()
    scraper = PureTextRAGScraper(domain=domain_to_test, ingestor=dummy_ingestor)
    
    # Execute the scraper pipeline
    await scraper.execute_pipeline()
    
    print("Test finished successfully.")

if __name__ == "__main__":
    asyncio.run(main())
