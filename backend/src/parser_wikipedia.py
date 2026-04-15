import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import re 

async def main():

    
    link =  "https://www.sciencedaily.com/releases/2026/04/260413043150.htm"

    md_generator = DefaultMarkdownGenerator(
        options = {
            "ignore_links": True,
            "ignore_images": True,
        }
    )

    browser_cfg = BrowserConfig(headless= False, text_mode = True)

    crawler_cfg = CrawlerRunConfig(
        cache_mode = CacheMode.BYPASS,
        excluded_tags=['header'],
        exclude_external_links=True,
        word_count_threshold=15,
        css_selector= "#headline, #subtitle, .dl-horizontal.dl-custom, .col-md-8.col-md-push-4",
        markdown_generator = md_generator                           
    )

    async with AsyncWebCrawler(config=browser_cfg) as crawl: 
        res = await crawl.arun(
            url = link,
            config = crawler_cfg)

    if (res.success): 
        print("parsato")

    else:
        print("Error: ",res.error_message)

    
    res_crawl= res.markdown
# Questa magia trasforma "[scoperta](https://...)" in "scoperta"
    parsed_text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', res_crawl)

    with open("risultato.md", "w", encoding="utf-8") as f:
     f.write(parsed_text)


    output= {"url": link, "domain": "sciencedaily.com","title":"","html_text":res.html,"parsed_text":parsed_text}
    return output
        
    

#asyncio.run(main())
