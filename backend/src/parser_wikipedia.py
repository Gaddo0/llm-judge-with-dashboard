import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re

async def parser_wikipedia(url: str, html_text: str = None) -> dict:
    """
    Estrae l'HTML dalla pagina di Wikipedia, lo converte in Markdown e lo ripulisce dal rumore
    (banner, link correlati).
    """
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
        excluded_tags=['header','footer','figure'], #esclude questi tag
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "#firstHeading, .mw-content-ltr.mw-parser-output", #cerca solo in questi tag/id/classi
        excluded_selector= "#mwfg, .infobox.sinottico", #tag/classi/id esclusi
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

    with open("medioevo.txt", "w", encoding="UTF-8") as f:
        f.write(parsed_text)
    

    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url,
        "domain": "it.wikipedia.org",
        "title": extracted_title,
        "html_text": html_text if html_text else (res.html or ""),
        "parsed_text": parsed_text
    }


    return output


if __name__ == "__main__":
    url = "https://it.wikipedia.org/wiki/Shin_Megami_Tensei:_Persona_4"
    result = asyncio.run(parser_wikipedia(url))