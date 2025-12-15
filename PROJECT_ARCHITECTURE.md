# Multi-Site Stream Extractor

## Project Structure

\firoz_vhi/
 main.py                 # Main menu - select and run scrapers
 web_player.py           # Flask web server for viewing streams
 scrapers/               # Scraper modules
    base_scraper.py     # Base class for all scrapers
    svt_scrap.py        # SVT Play scraper
    disney_scrap.py     # Disney+ placeholder
 data/                   # Output data files (CSV, M3U)
 templates/              # Web templates
 RUN_SCRAPER.bat         # Run scraper (Windows)
 START_SERVER.bat        # Start web server (Windows)
\
## Quick Start

1. Run scraper: python main.py
2. Start server: python web_player.py
3. Open browser: http://localhost:5000

## Available Scrapers

- SVT Play (Active)
- Disney+ (Coming Soon)
