import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re 

async def parser_sciencedaily(url: str, html_text: str = None) -> dict:

    
    #url =  "https://www.sciencedaily.com/releases/2026/04/260413043129.htm"

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    browser_cfg = BrowserConfig(headless= False, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=['header','dt','dd'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "#headline, #subtitle, .dl-horizontal.dl-custom, .col-md-8.col-md-push-4",
        excluded_selector= "#date_posted, #source, .no-print, .fullstory",
        markdown_generator = md_generator                           
    )

    target_url = f"raw:{html_text}" if html_text else url

    async with AsyncWebCrawler(config=browser_cfg) as crawl: 
        res = await crawl.arun(
            url = target_url,
            config = crawler_cfg)

    if (res.success): 
        print("parsato")


    else:
        print("Error: ",res.error_message)

    
    res_crawl= res.markdown
# Questa magia trasforma "[scoperta](https://...)" in "scoperta"
    parsed_text = re.sub('\*+', '', res_crawl)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('(?i)credit.*', '', parsed_text)

    with open("sciencedaily_5.md", "w", encoding="utf-8") as f:
     f.write(parsed_text)

    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url, # Manteniamo l'URL originale richiesto dal contratto
        "domain": "it.wikipedia.org",
        "title": extracted_title, 
        "html_text": res.html if res.html else (html_text if html_text else ""),
        "parsed_text": parsed_text
    }

    return output
        
    

#asyncio.run(parser_sciencedaily("https://www.sciencedaily.com/releases/2026/04/260413043129.htm"))
