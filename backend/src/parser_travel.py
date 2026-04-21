import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re 

async def parser_travel(url: str, html_text: str = None) -> dict:

    
    #url =  "https://it.wikipedia.org/wiki/Breaking_Bad"

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    browser_cfg = BrowserConfig(headless= False, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=['header','footer','figure'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= ".mw-content-ltr.mw-parser-output",
        excluded_selector= "#mwfg, .infobox.sinottico",
        markdown_generator = md_generator                           
    )
    if not html_text:
        async with AsyncWebCrawler(config=browser_cfg) as crawl: 
            res = await crawl.arun(
                url = url,
                config = crawler_cfg)

        if (res.success): 
            print("parsato")

        else:
            print("Error: ",res.error_message)
      
        res_crawl= res.markdown

    else:
        async with AsyncWebCrawler(config=browser_cfg) as crawl: 
            res = await crawl.arun(
                url = f"raw:{html_text}",
                config = crawler_cfg)

        if (res.success): 
            print("parsato html")

        else:
            print("Error: ",res.error_message)
                
        res_crawl= res.markdown

        

    pattern_fine_pagina = r'\n##\s*(?:Note|Voci correlate|Altri progetti|Collegamenti esterni|Bibliografia|Fonti)'

        # Tagliamo il testo esattamente dove inizia una di queste sezioni.
        # re.split taglia il testo in più pezzi. A noi serve solo il primo pezzo (indice [0]),
        # ovvero tutto l'articolo VERO prima che iniziassero le note!
    parsed_text = re.split(pattern_fine_pagina, res_crawl, flags=re.IGNORECASE)[0]


        # Questa magia trasforma "[scoperta](https://...)" in "scoperta"
    parsed_text = re.sub(r'\*+', '', parsed_text)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)


    with open("travel_5.md", "w", encoding="utf-8") as f:
        f.write(parsed_text)

    title= res.metadata.get('title','Titolo non trovato')

    output= {"url": url, "domain": "travel.gc.ca","title":title,"html_text":res.html,"parsed_text":parsed_text}
    return output
        
    

#asyncio.run(parser_travel("https://travel.gc.ca/destination/italy"))