#!/usr/bin/env python3
"""
SVT Play Web Player - Frontend Interface
Beautiful web interface to browse and play extracted streams
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, StreamingResponse, Response
import csv
import os
import requests
from datetime import datetime

app = FastAPI(title="SVT Play Web Player", version="1.0.0")

# Session for proxying requests
proxy_session = requests.Session()
proxy_session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': '*/*',
    'Accept-Language': 'sv-SE,sv;q=0.9,en;q=0.8',
    'Origin': 'https://www.svtplay.se',
    'Referer': 'https://www.svtplay.se/',
})

def load_streams(source: str = None):
    """
    Load streams from CSV files in data folder.
    
    Args:
        source: Specific source to load (e.g., 'svtplay'), or None for all
    """
    streams = []
    data_folder = 'data'
    
    # Also check root folder for legacy files
    legacy_files = ['svtplay_streams.csv']
    
    # Get CSV files from data folder
    if os.path.exists(data_folder):
        csv_files = [
            os.path.join(data_folder, f) 
            for f in os.listdir(data_folder) 
            if f.endswith('_streams.csv')
        ]
    else:
        csv_files = []
    
    # Add legacy files if they exist
    for legacy in legacy_files:
        if os.path.exists(legacy) and legacy not in csv_files:
            csv_files.append(legacy)
    
    # Filter by source if specified
    if source:
        csv_files = [f for f in csv_files if source in f]
    
    # Load all CSV files
    for csv_file in csv_files:
        try:
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Include all streams (HLS + DASH)
                    # Add source info if not present
                    if 'source' not in row:
                        row['source'] = os.path.basename(csv_file).replace('_streams.csv', '')
                    streams.append(row)
        except Exception as e:
            print(f"Error loading {csv_file}: {e}")
    
    return streams

def get_unique_videos():
    """Get unique videos with all available formats"""
    streams = load_streams()
    unique = {}
    
    for stream in streams:
        video_id = stream.get('video_id')
        url = stream.get('stream_url', '')
        fmt = stream.get('format', 'UNKNOWN')
        
        # Determine if stream is international or Sweden-only
        is_world = '/d0/world/' in url
        stream['geo_restricted'] = not is_world
        stream['region'] = 'World' if is_world else 'Sweden Only'
        
        # Determine stream type
        stream['stream_type'] = 'HLS' if 'HLS' in fmt.upper() else 'DASH'
        
        if video_id not in unique:
            # First time seeing this video - create entry with formats list
            stream['formats'] = [{
                'format': fmt,
                'url': url,
                'type': stream['stream_type']
            }]
            unique[video_id] = stream
        else:
            # Add this format to existing video
            unique[video_id]['formats'].append({
                'format': fmt,
                'url': url,
                'type': stream['stream_type']
            })
            
            # Update main stream URL: prefer international HLS > international DASH > Sweden HLS > Sweden DASH
            current_url = unique[video_id].get('stream_url', '')
            current_is_world = '/d0/world/' in current_url
            current_is_hls = 'HLS' in unique[video_id].get('format', '').upper()
            new_is_hls = 'HLS' in fmt.upper()
            
            # Priority: World HLS > World DASH > Sweden HLS > Sweden DASH
            should_replace = False
            if is_world and not current_is_world:
                should_replace = True
            elif is_world == current_is_world:
                if new_is_hls and not current_is_hls:
                    should_replace = True
                elif new_is_hls == current_is_hls and 'FULL' in fmt and 'FULL' not in unique[video_id].get('format', ''):
                    should_replace = True
            
            if should_replace:
                unique[video_id]['stream_url'] = url
                unique[video_id]['format'] = fmt
                unique[video_id]['stream_type'] = stream['stream_type']
                unique[video_id]['geo_restricted'] = stream['geo_restricted']
                unique[video_id]['region'] = stream['region']
    
    return list(unique.values())

@app.get('/', response_class=HTMLResponse)
async def index():
    """Main page"""
    return FileResponse('templates/index.html')

@app.get('/api/streams')
async def api_streams():
    """API endpoint to get all streams"""
    videos = get_unique_videos()
    return JSONResponse({
        'total': len(videos),
        'streams': videos
    })

@app.get('/api/stats')
async def api_stats():
    """API endpoint for statistics"""
    streams = load_streams()
    videos = get_unique_videos()
    
    stats = {
        'total_streams': len(streams),
        'unique_videos': len(videos),
        'hls_streams': len([s for s in streams if 'HLS' in s.get('format', '')]),
        'live_streams': len([s for s in streams if s.get('live', 'False') == 'True']),
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    return JSONResponse(stats)

def _get_playlist_file(source: str):
    """Helper function to get playlist file path"""
    # Check data folder first
    data_path = os.path.join('data', f'{source}_playlist.m3u')
    if os.path.exists(data_path):
        return FileResponse(
            data_path,
            media_type='application/vnd.apple.mpegurl',
            filename=f'{source}_playlist.m3u'
        )
    
    # Fallback to root folder (legacy)
    legacy_path = f'{source}_playlist.m3u'
    if os.path.exists(legacy_path):
        return FileResponse(
            legacy_path,
            media_type='application/vnd.apple.mpegurl',
            filename=f'{source}_playlist.m3u'
        )
    
    raise HTTPException(status_code=404, detail="Playlist not found")

@app.get('/playlist.m3u')
async def playlist_default():
    """Serve default M3U playlist"""
    return _get_playlist_file('svtplay')

@app.get('/playlist/{source}.m3u')
async def playlist(source: str):
    """Serve M3U playlist for specific source"""
    return _get_playlist_file(source)

@app.get('/proxy')
async def proxy_stream(request: Request):
    """Proxy stream URL to bypass CORS"""
    url = request.query_params.get('url')
    
    if not url:
        raise HTTPException(status_code=400, detail='No URL provided')
    
    try:
        # Fetch the content from SVT servers
        response = proxy_session.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        # Determine content type
        content_type = response.headers.get('Content-Type', 'application/octet-stream')
        
        # For m3u8 files, we need to rewrite the URLs inside
        if '.m3u8' in url or 'mpegurl' in content_type.lower():
            content = response.text
            
            # Rewrite relative URLs to absolute URLs
            base_url = '/'.join(url.split('/')[:-1])
            lines = content.split('\n')
            new_lines = []
            
            for line in lines:
                line = line.strip()
                if line and not line.startswith('#'):
                    # This is a URL line
                    if not line.startswith('http'):
                        # Relative URL - make it absolute
                        line = f"{base_url}/{line}"
                    # Proxy through our server
                    line = f"/proxy?url={line}"
                new_lines.append(line)
            
            content = '\n'.join(new_lines)
            
            return Response(
                content=content,
                media_type='application/vnd.apple.mpegurl',
                headers={
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Methods': 'GET, OPTIONS',
                    'Access-Control-Allow-Headers': '*',
                    'Cache-Control': 'no-cache'
                }
            )
        else:
            # For other content (TS segments, etc.), stream directly
            async def generate():
                for chunk in response.iter_content(chunk_size=8192):
                    yield chunk
            
            return StreamingResponse(
                generate(),
                media_type=content_type,
                headers={
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Methods': 'GET, OPTIONS',
                    'Access-Control-Allow-Headers': '*'
                }
            )
    
    except Exception as e:
        print(f"Proxy error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.options('/proxy')
async def proxy_options():
    """Handle CORS preflight"""
    return Response(
        content='',
        headers={
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, OPTIONS',
            'Access-Control-Allow-Headers': '*'
        }
    )

if __name__ == '__main__':
    import uvicorn
    
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    print("\n" + "="*60)
    print("🎬 SVT Play Web Player Starting...")
    print("="*60)
    print(f"\n✓ Streams loaded: {len(get_unique_videos())} videos")
    print(f"\n🌐 Open your browser and go to:")
    print(f"\n   http://localhost:5000")
    print(f"\n Press Ctrl+C to stop the server")
    print("="*60 + "\n")
    
    uvicorn.run(app, host='0.0.0.0', port=5000, log_level='info')

