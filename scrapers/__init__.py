"""
Scrapers Package
Contains all site-specific scrapers for stream extraction
"""

from .base_scraper import BaseScraper
from .svt_scrap import SVTScraper
from .disney_scrap import DisneyScraper

# Register available scrapers
AVAILABLE_SCRAPERS = {
    'svt': {
        'name': 'SVT Play',
        'class': SVTScraper,
        'description': 'Swedish public TV (svtplay.se)',
        'country': 'Sweden 🇸🇪',
        'status': 'active'
    },
    'disney': {
        'name': 'Disney+',
        'class': DisneyScraper,
        'description': 'Disney+ streaming service',
        'country': 'Global 🌍',
        'status': 'coming_soon'
    }
}

def get_scraper(scraper_id: str):
    """Get scraper instance by ID"""
    if scraper_id in AVAILABLE_SCRAPERS:
        scraper_info = AVAILABLE_SCRAPERS[scraper_id]
        if scraper_info['class'] is not None:
            return scraper_info['class']()
    return None

def list_scrapers():
    """List all available scrapers"""
    return AVAILABLE_SCRAPERS

