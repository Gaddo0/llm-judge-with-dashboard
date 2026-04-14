import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode

async def main(): 
    browser_cfg = BrowserConfig(headless= False)

    crawler_cfg = CrawlerRunConfig(cache_mode = CacheMode.BYPASS)

    async with AsyncWebCrawler(config=browser_cfg) as crawl: 
        frecette = await crawl.arun(
            url = "https://it.wikipedia.org/wiki/Freccette",
            config = crawler_cfg)

        heinze = await crawl.arun(
            url = "https://it.wikipedia.org/wiki/Gabriel_Heinze",
            config = crawler_cfg)

        persona= await crawl.arun(
            url = "https://it.wikipedia.org/wiki/Persona_(Marracash)",
            config = crawler_cfg)
        Gran_Premio_Belgio = await crawl.arun(
            url = "https://it.wikipedia.org/wiki/Gran_Premio_del_Belgio_2019",
            config = crawler_cfg)
        Breaking_Bad = await crawl.arun(
            url = "https://it.wikipedia.org/wiki/Breaking_Bad",
            config = crawler_cfg)
        

    if (frecette.success): 
        print(frecette.markdown)
        print("parsato\n")

   #     print(frecette.html)
    else:
        frecette.error_message("Suca non esiste")

        
    

asyncio.run(main())
