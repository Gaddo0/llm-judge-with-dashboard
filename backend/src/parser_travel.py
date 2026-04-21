import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re 

async def parser_travel(url: str, html_text: str = None)-> dict:

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    browser_cfg = BrowserConfig(headless= False, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=["nav"],
        exclude_external_links=True,
        word_count_threshold=15,
        delay_before_return_html=2.0,
        css_selector= "main ",
        excluded_selector="#wb-bc, .pagedetails, .gc-pg-hlpfl, .gc-toc, .panel.panel-default",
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

    
        # Questa magia trasforma "[scoperta](https://...)" in "scoperta"

    parsed_text = re.sub(r'\*+', '', parsed_text)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)
    


    with open("travel_5.md", "w", encoding="utf-8") as f:
     f.write(parsed_text)

    extracted_title = getattr(res, 'title', 'Titolo Non Trovato')

    output = {
        "url": url, # Manteniamo l'URL originale richiesto dal contratto
        "domain": "travel.gc.ca",
        "title": extracted_title, 
        "html_text": res.html if res.html else (html_text if html_text else ""),
        "parsed_text": parsed_text
    }

    return output
        
    

#asyncio.run(parser_ecb("https://www.ecb.europa.eu/press/blog/date/2024/html/ecb.blog240413~d9c8e7a1c5.en.html"))