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
            print("parsato")

        else:
            print("Error: ",res.error_message)
                
        res_crawl= res.markdown


    frasi_spia = [
    r"This blog post was published as",
    r"This article was published as",
    r"Check out The ECB Blog",
    r"For topics relating to banking supervision",
    r"subscribe for future posts",
    r"Read more about",
     r"For media queries" # Aggiungi qui altre varianti se ne trovi in futuro!
    ]

    pattern_pubblicita = '|'.join(frasi_spia)
    

    
    parsed_text = re.split(pattern_pubblicita, res_crawl, flags=re.IGNORECASE)[0]
    
        # Questa magia trasforma "[scoperta](https://...)" in "scoperta"

    parsed_text = re.sub(r'\*+', '', parsed_text)
    parsed_text = re.sub('#+', '', parsed_text)
    parsed_text = re.sub('_+', '', parsed_text)
    parsed_text = re.sub(r'\[.*?\]', '', parsed_text)


    with open("ecb_5.md", "w", encoding="utf-8") as f:
     f.write(parsed_text)

    title= res.metadata.get('title','Titolo non trovato')

    output= {"url": url, "domain": "ecb.europa.eu","title":title,"html_text":res.html,"parsed_text":parsed_text}
    return output
        
    

#asyncio.run(parser_ecb("https://www.ecb.europa.eu/press/blog/date/2024/html/ecb.blog240413~d9c8e7a1c5.en.html"))