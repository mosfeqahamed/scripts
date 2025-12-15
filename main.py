#!/usr/bin/env python3
"""
Multi-Site Stream Extractor
Main entry point - Select and run scrapers for different streaming sites
"""

import os
import sys
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scrapers import AVAILABLE_SCRAPERS, get_scraper


def clear_screen():
    """Clear terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_banner():
    """Print application banner"""
    print()
    print("╔" + "═" * 68 + "╗")
    print("║" + "  MULTI-SITE STREAM EXTRACTOR  ".center(68) + "║")
    print("║" + "  Extract streams from multiple streaming platforms  ".center(68) + "║")
    print("╚" + "═" * 68 + "╝")
    print()


def print_menu():
    """Print the main menu"""
    print("┌" + "─" * 68 + "┐")
    print("│" + "  SELECT A SCRAPER TO RUN:".ljust(68) + "│")
    print("├" + "─" * 68 + "┤")
    
    # List available scrapers
    for i, (scraper_id, info) in enumerate(AVAILABLE_SCRAPERS.items(), 1):
        status_icon = "✅" if info['status'] == 'active' else "🔜"
        status_text = "" if info['status'] == 'active' else " (Coming Soon)"
        
        line = f"  {i}. {status_icon} {info['name']} - {info['description']}{status_text}"
        print("│" + line.ljust(68) + "│")
    
    print("├" + "─" * 68 + "┤")
    print("│" + "  0. Exit".ljust(68) + "│")
    print("└" + "─" * 68 + "┘")
    print()


def get_user_choice() -> int:
    """Get user's menu choice"""
    while True:
        try:
            choice = input("Enter your choice: ").strip()
            
            if choice == '':
                continue
            
            choice = int(choice)
            
            if 0 <= choice <= len(AVAILABLE_SCRAPERS):
                return choice
            else:
                print(f"⚠️  Please enter a number between 0 and {len(AVAILABLE_SCRAPERS)}")
                
        except ValueError:
            print("⚠️  Please enter a valid number")
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            sys.exit(0)


def run_scraper(scraper_id: str):
    """Run a specific scraper"""
    scraper_info = AVAILABLE_SCRAPERS.get(scraper_id)
    
    if not scraper_info:
        print(f"❌ Scraper '{scraper_id}' not found!")
        return
    
    if scraper_info['status'] != 'active':
        print(f"\n⚠️  {scraper_info['name']} is not yet available.")
        print("   Status: Coming Soon")
        print()
        input("Press Enter to continue...")
        return
    
    # Get scraper instance
    scraper = get_scraper(scraper_id)
    
    if scraper is None:
        print(f"❌ Failed to initialize {scraper_info['name']} scraper!")
        return
    
    # Ask for max items
    print()
    print(f"🎬 {scraper_info['name']} Scraper")
    print(f"   Source: {scraper_info['country']}")
    print()
    
    try:
        max_input = input("Maximum items to extract (default: 100, 'all' for unlimited): ").strip().lower()
        if max_input == 'all' or max_input == '':
            max_items = None
            print()
            print("📊 Starting extraction (unlimited - all available items)...")
        else:
            max_items = int(max_input) if max_input else 100
            print()
            print(f"📊 Starting extraction (max {max_items} items)...")
    except ValueError:
        max_items = 100
        print()
        print(f"📊 Starting extraction (max {max_items} items)...")
    
    print()
    
    # Run the scraper
    try:
        result = scraper.run(max_items=max_items)
        
        if result.get('success'):
            print()
            print("✅ Extraction completed successfully!")
            print(f"   Streams extracted: {result.get('streams', 0)}")
            if result.get('csv_file'):
                print(f"   CSV file: {result.get('csv_file')}")
            if result.get('m3u_file'):
                print(f"   M3U file: {result.get('m3u_file')}")
        else:
            print()
            print("❌ Extraction failed or no streams found.")
            
    except Exception as e:
        print(f"\n❌ Error running scraper: {e}")
    
    print()
    input("Press Enter to continue...")


def list_output_files():
    """List all output files in data folder"""
    data_folder = "data"
    
    if not os.path.exists(data_folder):
        print("📁 No data folder found.")
        return
    
    files = os.listdir(data_folder)
    
    if not files:
        print("📁 No output files found.")
        return
    
    print()
    print("📁 Output Files:")
    print("─" * 50)
    
    for f in sorted(files):
        filepath = os.path.join(data_folder, f)
        size = os.path.getsize(filepath)
        size_str = f"{size / 1024:.1f} KB" if size > 1024 else f"{size} B"
        print(f"   • {f} ({size_str})")
    
    print()


def main():
    """Main application loop"""
    
    while True:
        clear_screen()
        print_banner()
        print_menu()
        
        # Show output files if any exist
        if os.path.exists("data") and os.listdir("data"):
            list_output_files()
        
        choice = get_user_choice()
        
        if choice == 0:
            print("\n👋 Goodbye!")
            break
        
        # Get scraper ID by index
        scraper_ids = list(AVAILABLE_SCRAPERS.keys())
        scraper_id = scraper_ids[choice - 1]
        
        # Run the selected scraper
        run_scraper(scraper_id)


if __name__ == "__main__":
    main()
