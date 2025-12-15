#!/usr/bin/env python3
"""
Base Scraper Class
Abstract base class that all scrapers must inherit from
"""

import os
import csv
import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Dict, Optional


class BaseScraper(ABC):
    """
    Abstract base class for all stream scrapers.
    Each site-specific scraper must implement the abstract methods.
    """
    
    # Scraper identification (override in subclass)
    SCRAPER_ID = "base"
    SCRAPER_NAME = "Base Scraper"
    SITE_URL = ""
    COUNTRY = "Unknown"
    
    # Output configuration
    DATA_FOLDER = "data"
    
    def __init__(self):
        """Initialize the scraper"""
        self.streams = []
        self.video_ids = set()
        self._ensure_data_folder()
    
    def _ensure_data_folder(self):
        """Ensure data folder exists"""
        if not os.path.exists(self.DATA_FOLDER):
            os.makedirs(self.DATA_FOLDER)
    
    def log(self, message: str, level: str = "INFO"):
        """Print log message with timestamp"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        prefix = {
            'INFO': '📋',
            'SUCCESS': '✅',
            'ERROR': '❌',
            'WARNING': '⚠️',
            'PROGRESS': '🔄'
        }.get(level, '📋')
        print(f"[{timestamp}] {prefix} {message}")
    
    @abstractmethod
    def discover_content(self) -> List[str]:
        """
        Discover content IDs from the site.
        Must be implemented by each scraper.
        
        Returns:
            List of content IDs (video IDs, show IDs, etc.)
        """
        pass
    
    @abstractmethod
    def get_stream_data(self, content_id: str) -> Optional[Dict]:
        """
        Get stream data for a specific content ID.
        Must be implemented by each scraper.
        
        Args:
            content_id: The ID of the content to fetch
            
        Returns:
            Dictionary with stream data or None if failed
        """
        pass
    
    @abstractmethod
    def extract_streams(self, content_id: str, data: Dict) -> List[Dict]:
        """
        Extract stream URLs from the data.
        Must be implemented by each scraper.
        
        Args:
            content_id: The content ID
            data: Raw data from get_stream_data
            
        Returns:
            List of stream dictionaries
        """
        pass
    
    def fetch_all_streams(self, content_ids: List[str], max_items: Optional[int] = 100) -> List[Dict]:
        """
        Fetch streams for all content IDs.
        
        Args:
            content_ids: List of content IDs to process
            max_items: Maximum number of items to process (None for unlimited)
            
        Returns:
            List of all extracted streams
        """
        total_to_process = len(content_ids) if max_items is None else min(len(content_ids), max_items)
        self.log(f"Fetching streams for {total_to_process} items...", "PROGRESS")
        
        all_streams = []
        successful = 0
        failed = 0
        
        items_to_process = content_ids if max_items is None else content_ids[:max_items]
        for i, content_id in enumerate(items_to_process, 1):
            try:
                data = self.get_stream_data(content_id)
                
                if data:
                    streams = self.extract_streams(content_id, data)
                    if streams:
                        all_streams.extend(streams)
                        successful += 1
                else:
                    failed += 1
                
                # Progress indicator
                if i % 10 == 0:
                    total = len(content_ids) if max_items is None else min(len(content_ids), max_items)
                    self.log(f"Progress: {i}/{total} (✓{successful} ✗{failed})", "PROGRESS")
                    
            except Exception as e:
                failed += 1
                self.log(f"Error processing {content_id}: {e}", "ERROR")
        
        self.log(f"Extraction complete: {successful} successful, {failed} failed", "SUCCESS")
        self.streams = all_streams
        return all_streams
    
    def get_csv_filename(self) -> str:
        """Get the CSV output filename"""
        return os.path.join(self.DATA_FOLDER, f"{self.SCRAPER_ID}_streams.csv")
    
    def get_m3u_filename(self) -> str:
        """Get the M3U output filename"""
        return os.path.join(self.DATA_FOLDER, f"{self.SCRAPER_ID}_playlist.m3u")
    
    def save_to_csv(self, streams: List[Dict] = None) -> str:
        """
        Save streams to CSV file.
        
        Args:
            streams: List of streams to save (uses self.streams if None)
            
        Returns:
            Path to the saved file
        """
        if streams is None:
            streams = self.streams
        
        if not streams:
            self.log("No streams to save!", "WARNING")
            return ""
        
        filename = self.get_csv_filename()
        self.log(f"Saving {len(streams)} streams to {filename}...", "PROGRESS")
        
        # Get all possible fieldnames from streams
        fieldnames = set()
        for stream in streams:
            fieldnames.update(stream.keys())
        fieldnames = sorted(list(fieldnames))
        
        # Ensure essential fields are first
        essential = ['video_id', 'title', 'stream_url', 'format']
        fieldnames = essential + [f for f in fieldnames if f not in essential]
        
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for stream in streams:
                row = {field: stream.get(field, 'N/A') for field in fieldnames}
                writer.writerow(row)
        
        self.log(f"Saved to {filename}", "SUCCESS")
        return filename
    
    def save_m3u_playlist(self, streams: List[Dict] = None) -> str:
        """
        Save streams as M3U playlist.
        
        Args:
            streams: List of streams to save (uses self.streams if None)
            
        Returns:
            Path to the saved file
        """
        if streams is None:
            streams = self.streams
        
        # Filter HLS streams only
        hls_streams = [s for s in streams if 'HLS' in s.get('format', '').upper()]
        
        if not hls_streams:
            self.log("No HLS streams found for M3U playlist", "WARNING")
            return ""
        
        # Deduplicate by video_id
        unique = {}
        for stream in hls_streams:
            vid = stream.get('video_id')
            if vid not in unique:
                unique[vid] = stream
        
        filename = self.get_m3u_filename()
        self.log(f"Creating M3U playlist {filename}...", "PROGRESS")
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write('#EXTM3U\n')
            f.write(f'#PLAYLIST:{self.SCRAPER_NAME} - {datetime.now().strftime("%Y-%m-%d")}\n\n')
            
            for stream in unique.values():
                title = stream.get('title', 'Unknown')
                url = stream.get('stream_url', '')
                category = stream.get('category', 'General')
                live = 'live' if stream.get('live') else 'video'
                
                f.write(f'#EXTINF:-1 tvg-name="{title}" group-title="{category}" tvg-type="{live}",{title}\n')
                f.write(f'{url}\n\n')
        
        self.log(f"Created playlist with {len(unique)} streams", "SUCCESS")
        return filename
    
    def run(self, max_items: Optional[int] = 100) -> Dict:
        """
        Main execution method. Runs the complete scraping workflow.
        
        Args:
            max_items: Maximum number of items to process
            
        Returns:
            Dictionary with results summary
        """
        self.print_header()
        
        # Step 1: Discover content
        self.log("Step 1: Discovering content...", "PROGRESS")
        content_ids = self.discover_content()
        self.log(f"Discovered {len(content_ids)} content IDs", "SUCCESS")
        
        if not content_ids:
            self.log("No content found!", "ERROR")
            return {'success': False, 'streams': 0}
        
        # Step 2: Fetch streams
        self.log("Step 2: Fetching streams...", "PROGRESS")
        streams = self.fetch_all_streams(content_ids, max_items)
        
        if not streams:
            self.log("No streams extracted!", "ERROR")
            return {'success': False, 'streams': 0}
        
        # Step 3: Save results
        self.log("Step 3: Saving results...", "PROGRESS")
        csv_file = self.save_to_csv(streams)
        m3u_file = self.save_m3u_playlist(streams)
        
        # Print summary
        self.print_summary(streams, csv_file, m3u_file)
        
        return {
            'success': True,
            'streams': len(streams),
            'csv_file': csv_file,
            'm3u_file': m3u_file
        }
    
    def print_header(self):
        """Print scraper header"""
        print()
        print("=" * 70)
        print(f"  {self.SCRAPER_NAME} Scraper".center(70))
        print(f"  {self.SITE_URL}".center(70))
        print("=" * 70)
        print()
    
    def print_summary(self, streams: List[Dict], csv_file: str, m3u_file: str):
        """Print extraction summary"""
        print()
        print("=" * 70)
        print("  EXTRACTION SUMMARY".center(70))
        print("=" * 70)
        print(f"  📺 Total streams: {len(streams)}")
        print(f"  🎬 Unique videos: {len(set(s.get('video_id') for s in streams))}")
        print(f"  📡 HLS streams: {len([s for s in streams if 'HLS' in s.get('format', '')])}")
        print(f"  📡 DASH streams: {len([s for s in streams if 'DASH' in s.get('format', '')])}")
        print()
        print("  📁 Output files:")
        if csv_file:
            print(f"     • {csv_file}")
        if m3u_file:
            print(f"     • {m3u_file}")
        print("=" * 70)
        print()

