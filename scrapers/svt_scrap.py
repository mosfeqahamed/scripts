#!/usr/bin/env python3
"""
SVT Play Scraper with Scrapling and GraphQL
Extracts streaming URLs from SVT Play (Swedish public TV)
Website: https://www.svtplay.se

Features:
- Scrapling for adaptive HTML scraping
- GraphQL API for comprehensive data fetching
- Multiple API endpoints for complete coverage
"""

import requests
import json
import re
import time
from datetime import datetime
from typing import List, Dict, Optional, Set

try:
    from scrapling import Fetcher
    SCRAPLING_AVAILABLE = True
except ImportError:
    SCRAPLING_AVAILABLE = False

from .base_scraper import BaseScraper


class SVTScraper(BaseScraper):
    """
    SVT Play stream extractor with Scrapling and GraphQL support.
    Extracts live channels and VOD streams from svtplay.se
    """
    
    # Scraper identification
    SCRAPER_ID = "svtplay"
    SCRAPER_NAME = "SVT Play"
    SITE_URL = "https://www.svtplay.se"
    COUNTRY = "Sweden 🇸🇪"
    
    # API endpoints
    API_BASE = "https://api.svt.se"
    GRAPHQL_URL = "https://api.svt.se/contento/graphql"
    
    # GraphQL queries for comprehensive data fetching
    GRAPHQL_QUERIES = {
        'all_programs': '''
            query {
                programAtillO {
                    flat {
                        id
                        name
                        slug
                    }
                }
            }
        ''',
        'program_details': '''
            query($path: String!) {
                detailsPage(path: $path) {
                    heading
                    id
                    associatedContent {
                        id
                        name
                        items {
                            item {
                                ... on Episode {
                                    id
                                    name
                                    videoSvtId
                                }
                                ... on Clip {
                                    id
                                    name
                                    videoSvtId
                                }
                            }
                        }
                    }
                }
            }
        ''',
        # Enhanced query to get ALL episodes from a program with seasons
        'program_all_episodes': '''
            query($path: String!) {
                detailsPage(path: $path) {
                    heading
                    id
                    content {
                        ... on TvShow {
                            id
                            name
                            seasons {
                                id
                                name
                                episodes {
                                    id
                                    name
                                    videoSvtId
                                }
                            }
                            allEpisodes {
                                id
                                name
                                videoSvtId
                            }
                            clips {
                                id
                                name
                                videoSvtId
                            }
                        }
                        ... on TvSeries {
                            id
                            name
                            seasons {
                                id
                                name
                                episodes {
                                    id
                                    name
                                    videoSvtId
                                }
                            }
                        }
                        ... on Single {
                            id
                            name
                            videoSvtId
                        }
                        ... on Episode {
                            id
                            name
                            videoSvtId
                        }
                    }
                    associatedContent {
                        id
                        name
                        selectionType
                        items {
                            item {
                                ... on Episode {
                                    id
                                    name
                                    videoSvtId
                                }
                                ... on Clip {
                                    id
                                    name
                                    videoSvtId
                                }
                                ... on Single {
                                    id
                                    name
                                    videoSvtId
                                }
                            }
                        }
                    }
                    tabs {
                        name
                        slug
                        selections {
                            id
                            name
                            items {
                                item {
                                    ... on Episode {
                                        id
                                        name
                                        videoSvtId
                                    }
                                    ... on Clip {
                                        id
                                        name
                                        videoSvtId
                                    }
                                }
                            }
                        }
                    }
                }
            }
        ''',
        # Query for listing pages (categories, genres with pagination)
        'listing_page': '''
            query($genre: String!, $offset: Int!, $limit: Int!) {
                genreListing(genre: $genre, offset: $offset, limit: $limit) {
                    totalHits
                    items {
                        ... on Teaser {
                            item {
                                ... on Episode {
                                    id
                                    videoSvtId
                                }
                                ... on Single {
                                    id
                                    videoSvtId
                                }
                                ... on TvShow {
                                    id
                                    slug
                                }
                            }
                        }
                    }
                }
            }
        ''',
        'start_page': '''
            query {
                startForSvtPlay {
                    selections {
                        id
                        name
                        items {
                            ... on Teaser {
                                item {
                                    ... on Episode {
                                        id
                                        name
                                        videoSvtId
                                    }
                                    ... on Single {
                                        id
                                        name
                                        videoSvtId
                                    }
                                }
                            }
                        }
                    }
                }
            }
        ''',
        'genre_page': '''
            query($genre: String!) {
                genrePage(genre: $genre) {
                    name
                    selections {
                        id
                        items {
                            ... on Teaser {
                                item {
                                    ... on Episode {
                                        id
                                        videoSvtId
                                    }
                                    ... on TvShow {
                                        id
                                        slug
                                    }
                                }
                            }
                        }
                    }
                }
            }
        ''',
        'channels': '''
            query {
                channels {
                    id
                    name
                    running {
                        ... on Episode {
                            id
                            videoSvtId
                        }
                    }
                }
            }
        ''',
        'live_channels': '''
            query {
                channels {
                    id
                    name
                    videoSvtId
                }
            }
        ''',
        # Search query for finding content
        'search': '''
            query($query: String!, $limit: Int!) {
                search(query: $query, limit: $limit) {
                    items {
                        ... on Episode {
                            id
                            videoSvtId
                        }
                        ... on Single {
                            id
                            videoSvtId
                        }
                        ... on TvShow {
                            id
                            slug
                        }
                    }
                }
            }
        '''
    }
    
    def __init__(self):
        """Initialize the SVT scraper"""
        super().__init__()
        self.session = requests.Session()
        self._setup_bypass()
        self.fetcher = None
        self._setup_scrapling()
    
    def _setup_scrapling(self):
        """Setup Scrapling fetcher for adaptive scraping"""
        if SCRAPLING_AVAILABLE:
            try:
                self.fetcher = Fetcher(
                    auto_match=True,  # Enable adaptive matching
                )
                self.log("Scrapling initialized for adaptive scraping", "SUCCESS")
            except Exception as e:
                self.log(f"Scrapling init failed: {e}, using fallback", "WARNING")
                self.fetcher = None
        else:
            self.log("Scrapling not installed, using requests fallback", "WARNING")
    
    def _setup_bypass(self):
        """Setup headers to bypass geo-restrictions"""
        swedish_ips = [
            '185.39.216.1',
            '194.71.11.1',
            '213.115.232.1',
        ]
        
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/html, */*',
            'Accept-Language': 'sv-SE,sv;q=0.9,en-SE;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Referer': 'https://www.svtplay.se/',
            'Origin': 'https://www.svtplay.se',
            'X-Forwarded-For': swedish_ips[0],
            'X-Real-IP': swedish_ips[0],
            'CF-IPCountry': 'SE',
            'True-Client-IP': swedish_ips[0]
        })
    
    def _graphql_request(self, query: str, variables: Dict = None) -> Optional[Dict]:
        """Execute a GraphQL query"""
        try:
            payload = {'query': query}
            if variables:
                payload['variables'] = variables
            
            response = self.session.post(
                self.GRAPHQL_URL,
                json=payload,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                if 'errors' in data:
                    return None
                return data.get('data')
            
        except Exception as e:
            self.log(f"GraphQL error: {e}", "ERROR")
        
        return None
    
    def _fetch_with_scrapling(self, url: str) -> Optional[str]:
        """Fetch page content using Scrapling or fallback to requests"""
        try:
            if self.fetcher and SCRAPLING_AVAILABLE:
                response = self.fetcher.get(url)
                return response.text if response else None
            else:
                response = self.session.get(url, timeout=15)
                if response.status_code == 200:
                    return response.text
        except Exception as e:
            self.log(f"Fetch error for {url}: {e}", "ERROR")
        
        return None
    
    def _extract_video_ids_from_html(self, html: str) -> Set[str]:
        """Extract video IDs from HTML content"""
        video_ids = set()
        
        # Multiple patterns to catch all video IDs
        patterns = [
            r'/video/([a-zA-Z0-9_-]{6,})',
            r'/klipp/([a-zA-Z0-9_-]{6,})',
            r'"videoSvtId"\s*:\s*"([a-zA-Z0-9_-]{6,})"',
            r'"videoId"\s*:\s*"([a-zA-Z0-9_-]{6,})"',
            r'"svtId"\s*:\s*"([a-zA-Z0-9_-]{6,})"',
            r'"id"\s*:\s*"([a-zA-Z0-9]{7})"',
            r'data-video-id="([a-zA-Z0-9_-]{6,})"',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, html)
            video_ids.update(matches)
        
        # Extract from __NEXT_DATA__ JSON
        next_data_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
        if next_data_match:
            try:
                data = json.loads(next_data_match.group(1))
                self._extract_ids_from_json(data, video_ids)
            except:
                pass
        
        return video_ids
    
    def _extract_ids_from_json(self, data, video_ids: Set[str]):
        """Recursively extract video IDs from JSON"""
        if isinstance(data, dict):
            for key in ['videoSvtId', 'videoId', 'svtId', 'id']:
                if key in data:
                    val = data[key]
                    if isinstance(val, str) and 6 <= len(val) <= 12 and val.replace('-', '').replace('_', '').isalnum():
                        video_ids.add(val)
            
            for value in data.values():
                self._extract_ids_from_json(value, video_ids)
        
        elif isinstance(data, list):
            for item in data:
                self._extract_ids_from_json(item, video_ids)
    
    def _fetch_program_episodes_via_api(self, slug: str) -> Set[str]:
        """Fetch all episodes for a program using REST API"""
        video_ids = set()
        
        # Try multiple API endpoints to get all episodes
        api_urls = [
            f"{self.API_BASE}/contento/v1/svtplay/slug/{slug}",
            f"{self.API_BASE}/contento/v1/svtplay/program/{slug}",
        ]
        
        for url in api_urls:
            try:
                response = self.session.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    self._extract_ids_from_json(data, video_ids)
            except:
                pass
        
        return video_ids
    
    def _discover_via_graphql(self) -> Set[str]:
        """Discover video IDs using GraphQL API"""
        video_ids = set()
        
        self.log("  Querying GraphQL API...", "PROGRESS")
        
        # Query start page
        data = self._graphql_request(self.GRAPHQL_QUERIES['start_page'])
        if data:
            self._extract_ids_from_json(data, video_ids)
            self.log(f"    Start page: found {len(video_ids)} IDs")
        
        # Query all programs (A-Ö)
        data = self._graphql_request(self.GRAPHQL_QUERIES['all_programs'])
        if data:
            programs = []
            self._extract_programs_from_json(data, programs)
            self.log(f"    Found {len(programs)} programs in A-Ö listing")
            
            # Get details for each program (processing all programs)
            total_programs = len(programs)
            self.log(f"    Processing all {total_programs} programs with FULL episode fetch...", "PROGRESS")
            
            for i, prog in enumerate(programs):
                slug = prog.get('slug', '')
                if slug:
                    before_count = len(video_ids)
                    
                    # Method 1: Enhanced GraphQL query for all episodes
                    prog_data = self._graphql_request(
                        self.GRAPHQL_QUERIES['program_all_episodes'],
                        {'path': f'/{slug}'}
                    )
                    if prog_data:
                        self._extract_ids_from_json(prog_data, video_ids)
                    
                    # Method 2: Fallback to basic details if enhanced query fails
                    if len(video_ids) == before_count:
                        prog_data = self._graphql_request(
                            self.GRAPHQL_QUERIES['program_details'],
                            {'path': f'/{slug}'}
                        )
                        if prog_data:
                            self._extract_ids_from_json(prog_data, video_ids)
                    
                    # Method 3: REST API for additional episodes
                    api_ids = self._fetch_program_episodes_via_api(slug)
                    video_ids.update(api_ids)
                    
                    if (i + 1) % 50 == 0:
                        self.log(f"    Processing programs: {i+1}/{total_programs} ({len(video_ids)} video IDs found so far)", "PROGRESS")
                    time.sleep(0.12)  # Slightly faster
        
        # Query genres with pagination
        genres = ['nyheter', 'dokumentar', 'serier', 'filmer', 'barn', 'underhallning', 'musik', 'sport', 
                  'kultur', 'samhalle', 'djur-natur', 'humor', 'livsstil-reality', 'scen', 'oppet-arkiv']
        self.log(f"    Querying {len(genres)} genres...", "PROGRESS")
        
        for genre in genres:
            # First query genre page
            data = self._graphql_request(
                self.GRAPHQL_QUERIES['genre_page'],
                {'genre': genre}
            )
            if data:
                before = len(video_ids)
                self._extract_ids_from_json(data, video_ids)
                
                # Try paginated listing for more content
                for offset in range(0, 500, 50):  # Get up to 500 items per genre
                    try:
                        listing_data = self._graphql_request(
                            self.GRAPHQL_QUERIES['listing_page'],
                            {'genre': genre, 'offset': offset, 'limit': 50}
                        )
                        if listing_data:
                            items_before = len(video_ids)
                            self._extract_ids_from_json(listing_data, video_ids)
                            # Stop if no new items found
                            if len(video_ids) == items_before:
                                break
                    except:
                        break
                    time.sleep(0.1)
                
                self.log(f"    Genre {genre}: +{len(video_ids) - before} IDs")
            time.sleep(0.2)
        
        # Query channels
        data = self._graphql_request(self.GRAPHQL_QUERIES['channels'])
        if data:
            self._extract_ids_from_json(data, video_ids)
        
        data = self._graphql_request(self.GRAPHQL_QUERIES['live_channels'])
        if data:
            self._extract_ids_from_json(data, video_ids)
        
        # Search for common Swedish terms to find more content
        search_terms = ['nyheter', 'sport', 'barn', 'film', 'serie', 'dokumentär', 'musik', 'jul', 'sommar']
        self.log(f"    Searching for additional content...", "PROGRESS")
        for term in search_terms:
            try:
                search_data = self._graphql_request(
                    self.GRAPHQL_QUERIES['search'],
                    {'query': term, 'limit': 100}
                )
                if search_data:
                    self._extract_ids_from_json(search_data, video_ids)
            except:
                pass
            time.sleep(0.2)
        
        return video_ids
    
    def _extract_programs_from_json(self, data, programs: List):
        """Extract program info from JSON"""
        if isinstance(data, dict):
            if 'slug' in data and 'name' in data:
                programs.append(data)
            for value in data.values():
                self._extract_programs_from_json(value, programs)
        elif isinstance(data, list):
            for item in data:
                self._extract_programs_from_json(item, programs)
    
    def _discover_via_html(self) -> Set[str]:
        """Discover video IDs by scraping HTML pages"""
        video_ids = set()
        
        # Comprehensive list of pages to scrape
        pages = [
            ('Homepage', self.SITE_URL),
            ('Channels', f'{self.SITE_URL}/kanaler'),
            ('News', f'{self.SITE_URL}/genre/nyheter'),
            ('Sports', f'{self.SITE_URL}/sport'),
            ('Documentary', f'{self.SITE_URL}/genre/dokumentar'),
            ('Series', f'{self.SITE_URL}/genre/serier'),
            ('Kids', f'{self.SITE_URL}/barn'),
            ('Movies', f'{self.SITE_URL}/genre/filmer'),
            ('Entertainment', f'{self.SITE_URL}/genre/underhallning'),
            ('Music', f'{self.SITE_URL}/genre/musik'),
            ('Popular', f'{self.SITE_URL}/populart'),
            ('Latest', f'{self.SITE_URL}/senaste'),
            ('A-Ö', f'{self.SITE_URL}/program'),
            # Additional categories
            ('Culture', f'{self.SITE_URL}/genre/kultur'),
            ('Society', f'{self.SITE_URL}/genre/samhalle'),
            ('Animals Nature', f'{self.SITE_URL}/genre/djur-natur'),
            ('Humor', f'{self.SITE_URL}/genre/humor'),
            ('Lifestyle Reality', f'{self.SITE_URL}/genre/livsstil-reality'),
            ('Stage', f'{self.SITE_URL}/genre/scen'),
            ('Open Archive', f'{self.SITE_URL}/oppet-arkiv'),
            ('Facts', f'{self.SITE_URL}/genre/fakta'),
            ('House Home', f'{self.SITE_URL}/genre/hus-hem'),
            # Special collections
            ('Christmas', f'{self.SITE_URL}/julstamning'),
            ('Nobel', f'{self.SITE_URL}/nobelpriset'),
            # Minority languages
            ('Finnish', f'{self.SITE_URL}/finska'),
            ('Sami', f'{self.SITE_URL}/samiska'),
            # Accessibility
            ('Audio Description', f'{self.SITE_URL}/syntolkat'),
            ('Sign Language', f'{self.SITE_URL}/teckensprak'),
        ]
        
        for name, url in pages:
            self.log(f"  Scraping {name}...", "PROGRESS")
            html = self._fetch_with_scrapling(url)
            if html:
                found = self._extract_video_ids_from_html(html)
                video_ids.update(found)
                self.log(f"    Found {len(found)} IDs")
            time.sleep(0.25)
        
        return video_ids
    
    def _discover_via_api(self) -> Set[str]:
        """Discover video IDs via REST API endpoints"""
        video_ids = set()
        
        self.log("  Querying REST API endpoints...", "PROGRESS")
        
        # Comprehensive list of API endpoints
        api_endpoints = [
            '/contento/v1/svtplay/start',
            '/contento/v1/svtplay/popular',
            '/contento/v1/svtplay/latest',
            '/contento/v1/svtplay/channels',
            '/contento/v1/svtplay/live',
            # Genre endpoints
            '/contento/v1/svtplay/genre/nyheter',
            '/contento/v1/svtplay/genre/dokumentar',
            '/contento/v1/svtplay/genre/serier',
            '/contento/v1/svtplay/genre/filmer',
            '/contento/v1/svtplay/genre/barn',
            '/contento/v1/svtplay/genre/underhallning',
            '/contento/v1/svtplay/genre/musik',
            '/contento/v1/svtplay/genre/sport',
            '/contento/v1/svtplay/genre/kultur',
            '/contento/v1/svtplay/genre/samhalle',
            '/contento/v1/svtplay/genre/fakta',
            # Special collections
            '/contento/v1/svtplay/oppet-arkiv',
            '/contento/v1/svtplay/barn',
            '/contento/v1/svtplay/sport',
        ]
        
        for endpoint in api_endpoints:
            try:
                response = self.session.get(f"{self.API_BASE}{endpoint}", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    before = len(video_ids)
                    self._extract_ids_from_json(data, video_ids)
                    if len(video_ids) > before:
                        self.log(f"    {endpoint}: +{len(video_ids) - before} IDs")
            except:
                pass
            time.sleep(0.15)
        
        return video_ids
    
    def discover_content(self) -> List[str]:
        """Discover video IDs using all available methods"""
        self.log("Discovering content from SVT Play...", "PROGRESS")
        
        all_video_ids = set()
        
        # Method 1: GraphQL API (most comprehensive)
        self.log("Method 1: GraphQL API", "PROGRESS")
        graphql_ids = self._discover_via_graphql()
        all_video_ids.update(graphql_ids)
        self.log(f"  GraphQL: {len(graphql_ids)} unique IDs", "SUCCESS")
        
        # Method 2: HTML scraping with Scrapling
        self.log("Method 2: HTML Scraping (Scrapling)", "PROGRESS")
        html_ids = self._discover_via_html()
        new_from_html = html_ids - all_video_ids
        all_video_ids.update(html_ids)
        self.log(f"  HTML: {len(html_ids)} IDs ({len(new_from_html)} new)", "SUCCESS")
        
        # Method 3: REST API
        self.log("Method 3: REST API", "PROGRESS")
        api_ids = self._discover_via_api()
        new_from_api = api_ids - all_video_ids
        all_video_ids.update(api_ids)
        self.log(f"  REST API: {len(api_ids)} IDs ({len(new_from_api)} new)", "SUCCESS")
        
        # Filter out invalid IDs
        valid_ids = [
            vid for vid in all_video_ids 
            if vid and 6 <= len(vid) <= 12 and vid.replace('-', '').replace('_', '').isalnum()
        ]
        
        self.log(f"Total unique video IDs: {len(valid_ids)}", "SUCCESS")
        return valid_ids
    
    def get_stream_data(self, content_id: str) -> Optional[Dict]:
        """Get video metadata and streams from SVT API"""
        api_urls = [
            f"{self.API_BASE}/videoplayer-api/video/{content_id}",
            f"{self.API_BASE}/video/{content_id}",
        ]
        
        for url in api_urls:
            try:
                response = self.session.get(url, timeout=10)
                if response.status_code == 200:
                    return response.json()
            except:
                continue
        
        return None
    
    def extract_streams(self, content_id: str, data: Dict) -> List[Dict]:
        """Extract streaming URLs from video data"""
        streams = []
        
        try:
            title = data.get('programTitle', data.get('name', 'Unknown'))
            video_refs = data.get('videoReferences', [])
            
            if not video_refs:
                return []
            
            for ref in video_refs:
                url = ref.get('url', '')
                if not url:
                    continue
                
                is_world = '/d0/world/' in url
                
                stream = {
                    'video_id': content_id,
                    'title': title,
                    'stream_url': url,
                    'format': ref.get('format', 'UNKNOWN').upper(),
                    'player_type': ref.get('playerType', 'N/A'),
                    'bitrate': ref.get('bitrate', 0),
                    'duration': data.get('materialLength', 0),
                    'live': data.get('live', False),
                    'valid_until': data.get('validUntil', 'N/A'),
                    'description': str(data.get('description', ''))[:200],
                    'season': data.get('season', 'N/A'),
                    'episode': data.get('episode', 'N/A'),
                    'category': data.get('category', 'N/A'),
                    'region': 'World' if is_world else 'Sweden',
                    'geo_restricted': not is_world,
                    'source': self.SCRAPER_ID,
                    'extracted_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                
                streams.append(stream)
                
        except Exception as e:
            self.log(f"Error extracting streams from {content_id}: {e}", "ERROR")
        
        return streams


# Allow running this scraper directly
if __name__ == "__main__":
    scraper = SVTScraper()
    scraper.run(max_items=200)
