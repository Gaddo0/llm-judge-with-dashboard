import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re 

async def parser_wikipedia(url: str, html_text: str = None) -> dict:

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    # RISOLTO: Modificato in headless=True per funzionare con le API
    browser_cfg = BrowserConfig(headless=True, text_mode=True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=['header','footer','figure'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= ".mw-content-ltr.mw-parser-output",
        excluded_selector= "#mwfg, .infobox.sinottico",
        markdown_generator = md_generator                           
    )

    # RISOLTO: Gestione corretta dell'html_text per la POST /parse
    target_url = f"raw:{html_text}" if html_text else url

    async with AsyncWebCrawler(config=browser_cfg) as crawl: 
        res = await crawl.arun(
            url = target_url,
            config = crawler_cfg)

    if res.success: 
        print("parsato")
    else:
        print("Error: ", res.error_message)

    res_crawl = res.markdown

    pattern_fine_pagina = r'\n##\s*(?:Note|Voci correlate|Altri progetti|Collegamenti esterni|Bibliografia|Fonti)'

    # Parsing del testo
    parsed_text = re.split(pattern_fine_pagina, res_crawl, flags=re.IGNORECASE)[0]
    parsed_text = re.sub(r'\*+', '', parsed_text)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)
    
    # Salvataggio debug
    with open("wikipedia_5.md", "w", encoding="utf-8") as f:
        f.write(parsed_text)

    # Estrazione dinamica del titolo (se possibile) e fix del dizionario
    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url, # Manteniamo l'URL originale richiesto dal contratto
        "domain": "it.wikipedia.org",
        "title": extracted_title, 
        "html_text": res.html if res.html else (html_text if html_text else ""),
        "parsed_text": parsed_text
    }
    return output
