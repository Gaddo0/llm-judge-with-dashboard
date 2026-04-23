import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re

async def parser_ecb(url: str, html_text: str = None)-> dict:

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    browser_cfg = BrowserConfig(headless= False, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        #excluded_tags=['label'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "title,main ",
        excluded_selector= ".ecb-publicationDate, .ecb-authors, .info-box.-blue.-stars.-italic, .related-topics, .title, .ecb-small, .ecb-footnoteinlinetext, .title ul .footnotes, div.footnotes, [data-footnote-id], [id^='footnote-'], .address-box.-top-arrow ",
        markdown_generator = md_generator
    )

    target_url = f"raw:{html_text}" if html_text else url
    
    async with AsyncWebCrawler(config=browser_cfg) as crawl:
            res = await crawl.arun(
                url = target_url,
                config = crawler_cfg)

    if not res.success:
        # Lanciamo una ConnectionError per segnalare che è un problema di raggiungibilità
        raise ConnectionError(f"Impossibile scaricare la pagina: {res.error_message}")
    
    res_crawl = res.markdown
    if not res_crawl: # Sicurezza extra se il markdown generato è vuoto
        res_crawl = ""



    frasi_spia = [
    r"This blog post was published as",
    r"This article was published as",
    r"Check out The ECB Blog",
    r"For topics relating to banking supervision",
    r"subscribe for future posts",
    r"Read more about",
    r"For media queries"
    ]

    pattern_pubblicita = '|'.join(frasi_spia)
    

    
    parsed_text = re.split(pattern_pubblicita, res_crawl, flags=re.IGNORECASE)[0]
    

    parsed_text = re.sub(r'\*+', '', parsed_text)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)

    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url, # Manteniamo l'URL originale richiesto dal contratto
        "domain": "it.wikipedia.org",
        "title": extracted_title,
        "html_text": html_text if html_text else (res.html or ""),
        "parsed_text": parsed_text
    }

    return output