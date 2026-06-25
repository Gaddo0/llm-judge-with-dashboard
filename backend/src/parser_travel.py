import asyncio
import re
import requests
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

async def parser_travel(url: str, html_text: str = None)-> dict:
    """
    Estrae l'HTML dalla pagina di Travel Canada, lo converte in Markdown e lo ripulisce dal rumore
    (banner, link correlati).
    """
    extracted_title = "Titolo non trovato"

    if not html_text:
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            response = requests.get(url, headers=headers, timeout=15)
            response.encoding = 'utf-8'
            if response.status_code == 200:
                html_text = response.text
        except Exception as e:
            print(f"Errore nel download preventivo: {e}")

    if html_text:
        match = re.search(r'<title[^>]*>(.*?)</title>', html_text, re.IGNORECASE | re.DOTALL)
        if match:
            extracted_title = match.group(1).strip()

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    """
    Configurazione crawler e browser per ricerca più precisa. La ricerca avviene solo nelle sezioni
    rilevanti
    """
    browser_cfg = BrowserConfig(headless= True, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=["nav"],
        exclude_external_links=True,
        word_count_threshold=15,
        delay_before_return_html=2.0,
        css_selector= "main ",  #cerca solo in questi tag/id/classi
        excluded_selector="#wb-bc, .pagedetails, .gc-pg-hlpfl, .gc-toc, .panel.panel-default",  #tag/classi/id esclusi
        markdown_generator = md_generator
    )

    target_url = f"raw:{html_text}" if html_text else url #gestione URL bloccato
    
    async with AsyncWebCrawler(config=browser_cfg) as crawl:
            res = await crawl.arun(
                url = target_url,
                config = crawler_cfg)

    # Gestione errori

    if not res.success:
        raise ConnectionError(f"Impossibile scaricare la pagina: {res.error_message}")
    
    res_crawl = res.markdown
    if not res_crawl:
        res_crawl = ""

    #Parsing testo

    frasi_spia = [
        r"Report a problem on this page",
        r"Share this page",
        r"Date modified:",
        r"Did you find this page helpful",
        r"Related links"
    ]

    pattern_pubblicita = '|'.join(frasi_spia)
    pattern_indice = r'On this page.*?\n\s*\n'
    parsed_text = re.split(pattern_pubblicita, res_crawl, flags=re.IGNORECASE)[0]
    parsed_text = re.sub(pattern_indice, '', parsed_text, flags=re.IGNORECASE | re.DOTALL)
    #parsed_text = re.sub(r'_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)

    output = {
        "url": url,
        "domain": "travel.gc.ca",
        "title": extracted_title,
        "html_text": html_text if html_text else (res.html or ""),
        "parsed_text": parsed_text
    }

    return output


if __name__ == "__main__":
    url="https://travel.gc.ca/travelling/children/consent-letter"
    asyncio.run(parser_travel(url))



