"""
Web Scraper Module for Nexus AI In-Memory Ingestion.
Discovers and scrapes text content from a target domain, cleaning and formatting
the output, and passing it directly into the VectorDBIngestor via RAM.
"""

import asyncio
import logging
import re
from typing import List, Any
from urllib.parse import urlparse
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

class PureTextRAGScraper:
    """
    Executes asynchronous crawl operations to extract markdown from web targets.
    Directly forwards extracted clean text to the vector database memory pipeline.
    """

    def __init__(self, domain: str, ingestor: Any = None):
        """
        Initializes the web scraper with the specified domain and vector ingestor instance.
        Maintains target URL state and direct memory ingestion handlers.
        """
        self.domain = domain
        self.ingestor = ingestor

    def _normalize_url(self, url: str) -> str:
        """
        Standardizes URL structures to prevent duplicate scraping passes across variants.
        Strips redundant index filenames and trailing path slashes.
        """
        parsed = urlparse(url)
        clean_path = parsed.path.rstrip("/")
        if clean_path in ("/index.php", "/index.html"):
            clean_path = ""
        return f"{parsed.scheme}://{parsed.netloc}{clean_path}"

    async def discover_urls(self) -> List[str]:
        """
        Launches a headless browser to detect and aggregate unique internal links on the homepage.
        Returns a deduplicated list of navigable target URLs for batch scraping.
        """
        logging.info(f"Using headless browser to discover links on {self.domain}...")
        
        browser_config = BrowserConfig(headless=True)
        run_config = CrawlerRunConfig(delay_before_return_html=2.0) 
        
        try:
            async with AsyncWebCrawler(config=browser_config) as crawler:
                result = await crawler.arun(self.domain, config=run_config)
                
                if not result.success:
                    logging.error("Failed to load the homepage for link discovery.")
                    return [self.domain]
                
                internal_links = result.links.get("internal", [])
                raw_urls = [link.get('href') for link in internal_links if link.get('href')]
                
                seen = set()
                unique_urls = []
                for url in raw_urls:
                    normalized = self._normalize_url(url)
                    if normalized not in seen:
                        seen.add(normalized)
                        unique_urls.append(normalized)
                
                domain_normalized = self._normalize_url(self.domain)
                if domain_normalized not in seen:
                    unique_urls.append(domain_normalized)
                
                logging.info(f"Discovery complete. Found {len(unique_urls)} unique internal links.")
                return unique_urls
                
        except Exception as e:
            logging.error(f"Critical failure during link discovery: {e}")
            return [self.domain]

    def _clean_content(self, text: str) -> str:
        """
        Filters out promotional banners, image tags, call-to-action buttons, and line noise.
        Generates clean markdown context suitable for LLM comprehension and embedding.
        """
        if not text:
            return ""
        
        text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
        text = re.sub(
            r'\[\s*(?:Learn More|Explore Services?|Contact Now|Contact Us|Apply|Send Message|Get in Touch)\s*\]\s*\([^)]*\)',
            '', text, flags=re.IGNORECASE
        )
        text = re.sub(r'\[([\+\d\s\-]+)\]\s*\(tel:[^)]*\)', r'\1', text)
        text = re.sub(r'\[\s*\]\(.*?\)', '', text)
        text = re.sub(r'\[([^\]]+)\](?!\s*\()', r'\1', text)
        text = re.sub(r'^\s*0\d\s*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*$', '', text, flags=re.MULTILINE)
        
        unique_lines = []
        prev_stripped = None
        for line in text.split('\n'):
            stripped = line.strip()
            if not stripped:
                unique_lines.append('')
                prev_stripped = None
                continue
            if stripped != prev_stripped:
                unique_lines.append(line)
            prev_stripped = stripped
        text = '\n'.join(unique_lines)
        
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    async def scrape_and_process(self, urls: List[str]) -> None:
        """
        Iterates over target URLs to extract clean text streams without filesystem writes.
        Pushes extracted structured markdown directly to the in-memory vector ingestor.
        """
        if not urls:
            return

        logging.info("Initializing Phase 2 multi-URL crawler...")
        browser_config = BrowserConfig(headless=True)
        run_config = CrawlerRunConfig(
            stream=True, 
            delay_before_return_html=2.0,
            excluded_tags=['img', 'svg', 'picture', 'nav', 'footer', 'header', 'aside'],
            remove_overlay_elements=True
        ) 

        try:
            async with AsyncWebCrawler(config=browser_config) as crawler:
                async for result in await crawler.arun_many(urls, config=run_config):
                    if result.success:
                        content = getattr(result.markdown, 'fit_markdown', None)
                        if not content or not content.strip():
                            content = getattr(result.markdown, 'raw_markdown', "")
                            
                        clean_text = self._clean_content(content)
                        
                        if clean_text and self.ingestor:
                            rag_content = f"---\nsource_url: {result.url}\n---\n\n{clean_text}"
                            self.ingestor.process_and_ingest_memory(result.url, rag_content)
                    else:
                        logging.error(f"Scrape failed: {result.url}")
        except Exception as e:
            logging.error(f"Crawler session encountered a fatal error: {e}")

    async def _extract_footer(self) -> None:
        """
        Specifically extracts corporate footer elements to retain vital contact information.
        Formats footer metadata into a structured RAG chunk and ingests to memory.
        """
        logging.info("Extracting footer content from homepage...")
        browser_config = BrowserConfig(headless=True)
        run_config = CrawlerRunConfig(
            delay_before_return_html=2.0,
            css_selector='footer',
            excluded_tags=['img', 'svg', 'picture'],
            remove_overlay_elements=True
        )

        try:
            async with AsyncWebCrawler(config=browser_config) as crawler:
                result = await crawler.arun(self.domain, config=run_config)
                if not result.success:
                    return

                content = getattr(result.markdown, 'raw_markdown', "")
                clean_text = self._clean_content(content)

                if clean_text and self.ingestor:
                    rag_content = f"---\nsource_url: {self.domain}\nsection: footer\n---\n\n## Website Footer — Contact & Company Information\n\n{clean_text}"
                    self.ingestor.process_and_ingest_memory(f"{self.domain}/footer", rag_content)

        except Exception as e:
            logging.error(f"Footer extraction failed: {e}")

    async def execute_pipeline(self) -> None:
        """
        Coordinates discovery, footer capture, and full multi-page content extraction.
        Executes end-to-end web ingestion asynchronously into vector memory space.
        """
        try:
            urls_to_scrape = await self.discover_urls()
            await self._extract_footer()
            await self.scrape_and_process(urls_to_scrape)
            logging.info("In-Memory RAG scraping pipeline finished.")
        except Exception as e:
            logging.error(f"Pipeline execution aborted: {e}")