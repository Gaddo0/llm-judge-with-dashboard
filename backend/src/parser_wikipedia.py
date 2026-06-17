import asyncio
import re
import requests
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

async def parser_wikipedia(url: str, html_text: str = None) -> dict:
    """
    Estrae l'HTML dalla pagina di Wikipedia, lo converte in Markdown e lo ripulisce dal rumore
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
    browser_cfg = BrowserConfig(headless=True, text_mode=True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=['header','footer','figure'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "#firstHeading, .mw-content-ltr.mw-parser-output",
        excluded_selector= "#mwfg, .infobox.sinottico",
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

    pattern_fine_pagina = r'\n##\s*(?:Note|Voci correlate|Altri progetti|Collegamenti esterni|Bibliografia|Fonti)'
    parsed_text = re.split(pattern_fine_pagina, res_crawl, flags=re.IGNORECASE)[0]
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)
    parsed_text = re.sub(r'\#', '', parsed_text) #eliminare
    parsed_text = re.sub(r'\*', '', parsed_text) #eliminare
    parsed_text = re.sub(r'\|+', ' ', parsed_text)

    output = {
        "url": url,
        "domain": "it.wikipedia.org",
        "title": extracted_title,
        "html_text": html_text if html_text else (res.html or ""),
        "parsed_text": parsed_text
    }


    return output


if __name__ == "__main__":
    url = "https://it.wikipedia.org/wiki/AK-47"
    result = asyncio.run(parser_wikipedia(url))