import asyncio
import os
import sys
import logging
from urllib.parse import urlparse

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from core.scraper import PureTextRAGScraper

logging.basicConfig(level=logging.INFO)

class DummyIngestor:
    """
    Simulates a vector ingestor for testing web crawling routines.
    Logs extraction metrics without writing data to persistent vector indices.
    """
    def __init__(self):
        """
        Initializes the mock test ingestor instance.
        """
        pass

    def process_and_ingest_memory(self, url: str, rag_content: str):
        """
        Captures mock extracted text strings and logs character length metrics.
        Validates in-memory streaming behaviors for crawler execution pipelines.
        """
        logging.info(f"Successfully scraped content from {url}. Length: {len(rag_content)} chars.")

async def main():
    """
    Executes mock link discovery and footer extraction pipelines against a test domain.
    Verifies browser automation and text parsing workflows in isolation.
    """
    domain_to_test = "https://example.com/"
    dummy_ingestor = DummyIngestor()
    scraper = PureTextRAGScraper(domain=domain_to_test, ingestor=dummy_ingestor)
    await scraper.execute_pipeline()

if __name__ == "__main__":
    asyncio.run(main())

