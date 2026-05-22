
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re
import asyncio

async def parser_ecb(url: str, html_text: str = None)-> dict:
    """
    Estrae l'HTML dalla pagina della BCE, lo converte in Markdown e lo ripulisce dal rumore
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

    browser_cfg = BrowserConfig(headless= True, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "title,main ", #cerca solo in questi tag/id/classi
        excluded_selector= ".ecb-publicationDate, .ecb-authors, .info-box.-blue.-stars.-italic, .related-topics, .title, .ecb-small, .ecb-footnoteinlinetext, .title ul .footnotes, div.footnotes, [data-footnote-id], [id^='footnote-'], .address-box.-top-arrow ", #tag/classi/id esclusi
        markdown_generator = md_generator
    )

    target_url = f"raw:{html_text}" if html_text else url
    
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
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)
    parsed_text = re.sub(r'\#', '', parsed_text) #eliminare
    parsed_text = re.sub(r'\*', '', parsed_text) #eliminare


    with open("goldentext_grezzo.txt", "w", encoding="UTF-8") as f:
        f.write(parsed_text)


    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url,
        "domain": "www.ecb.europa.eu",
        "title": extracted_title,
        "html_text": html_text if html_text else (res.html or ""),
        "parsed_text": parsed_text
    }

    return output


if __name__ == "__main__":
    url = ""
    result = asyncio.run(parser_ecb(url)) 