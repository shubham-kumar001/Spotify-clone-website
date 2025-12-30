from flask import Flask, render_template, jsonify, request, send_from_directory
import json
import os
import uuid
from datetime import datetime
import mimetypes
from pathlib import Path

app = Flask(__name__)

# Configure paths
DB_FILE = 'database.json'
AUDIO_FOLDER = 'static/audio'
COVERS_FOLDER = 'static/covers'

# Create directories if they don't exist (with error handling)
try:
    os.makedirs(AUDIO_FOLDER, exist_ok=True)
except FileExistsError:
    print(f"Note: {AUDIO_FOLDER} already exists (might be a file). Using existing directory.")

try:
    os.makedirs(COVERS_FOLDER, exist_ok=True)
except FileExistsError:
    print(f"Note: {COVERS_FOLDER} already exists (might be a file). Using existing directory.")

def scan_audio_folder():
    """Scan audio folder for MP3 files and extract metadata from filenames"""
    audio_files = []
    
    try:
        files = os.listdir(AUDIO_FOLDER)
    except FileNotFoundError:
        print(f"Warning: {AUDIO_FOLDER} folder not found. Creating it...")
        os.makedirs(AUDIO_FOLDER, exist_ok=True)
        return audio_files
    
    for file in files:
        if file.lower().endswith(('.mp3', '.wav', '.ogg', '.m4a', '.flac')):
            # Remove extension and clean filename
            filename = os.path.splitext(file)[0]
            
            # Try to extract artist and title from filename
            # Common patterns: "Artist - Title.mp3" or "Artist - Title (feat. Someone).mp3"
            if ' - ' in filename:
                parts = filename.split(' - ', 1)
                artist = parts[0].strip()
                title = parts[1].strip()
            elif '-' in filename:
                parts = filename.split('-', 1)
                artist = parts[0].strip()
                title = parts[1].strip()
            else:
                artist = "Unknown Artist"
                title = filename
            
            # Clean up title (remove anything in parentheses for album name)
            album_title = title.split(' (')[0] if ' (' in title else title
            album_title = album_title.split(' [')[0] if ' [' in album_title else album_title
            
            # Get file size for duration estimation
            try:
                file_path = os.path.join(AUDIO_FOLDER, file)
                file_size = os.path.getsize(file_path)
                # Rough estimation: ~1 MB per minute for MP3
                estimated_duration = min(600, max(120, int((file_size / 1000000) * 60)))
            except:
                estimated_duration = 180  # Default 3 minutes
            
            audio_files.append({
                'filename': file,
                'title': title,
                'artist': artist,
                'album': album_title,
                'genre': guess_genre(title, artist),
                'year': datetime.now().year,
                'size': file_size if 'file_size' in locals() else 0,
                'duration': estimated_duration
            })
    
    return audio_files

def guess_genre(title, artist):
    """Simple genre guessing based on keywords in title/artist"""
    title_lower = title.lower()
    artist_lower = artist.lower()
    
    genre_keywords = {
        'Pop': ['pop', 'top 40', 'radio', 'ed sheeran', 'taylor swift', 'justin bieber', 'ariana grande', 'dua lipa'],
        'Rock': ['rock', 'metal', 'punk', 'alternative', 'nirvana', 'ac/dc', 'metallica', 'guns n roses'],
        'Hip Hop': ['rap', 'hip hop', 'hip-hop', 'trap', 'drill', 'eminem', 'kendrick', 'drake', 'kanye'],
        'Electronic': ['electronic', 'edm', 'house', 'techno', 'trance', 'dubstep', 'skrillex', 'tiesto', 'martin garrix'],
        'Jazz': ['jazz', 'blues', 'soul', 'louis armstrong', 'ella fitzgerald', 'miles davis'],
        'Classical': ['classical', 'orchestra', 'symphony', 'beethoven', 'mozart', 'bach', 'chopin'],
        'Indie': ['indie', 'alternative', 'arctic monkeys', 'tame impala', 'the 1975'],
        'R&B': ['r&b', 'rnb', 'rhythm and blues', 'usher', 'chris brown', 'bruno mars'],
        'Country': ['country', 'folk', 'bluegrass', 'johnny cash', 'taylor swift', 'carrie underwood'],
        'Bollywood': ['bollywood', 'arijit', 'kumar', 'kishore', 'lata', 'rahman', 't-series'],
        'Punjabi': ['punjabi', 'diljit', 'guru', 'randhawa', 'badshah'],
        'K-Pop': ['k-pop', 'bts', 'blackpink', 'exo', 'twice']
    }
    
    for genre, keywords in genre_keywords.items():
        for keyword in keywords:
            if keyword in title_lower or keyword in artist_lower:
                return genre
    
    return "Other"

def generate_default_cover(artist, title):
    """Generate a simple color-based cover image URL based on artist/title"""
    # Create a consistent color based on artist name
    import hashlib
    color_hash = hashlib.md5(artist.encode()).hexdigest()[:6]
    title_short = title[:15] + '...' if len(title) > 15 else title
    artist_short = artist[:15] + '...' if len(artist) > 15 else artist
    return f'https://via.placeholder.com/300x300/{color_hash}/ffffff?text={artist_short}+%0A{title_short}'

def init_database():
    """Initialize or update database from audio folder"""
    db = {
        "users": [],
        "songs": [],
        "playlists": [],
        "current_user": None,
        "version": "2.0"
    }
    
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                existing_db = json.load(f)
                # Preserve existing data
                db["users"] = existing_db.get("users", [])
                db["playlists"] = existing_db.get("playlists", [])
                db["current_user"] = existing_db.get("current_user")
                db["songs"] = existing_db.get("songs", [])
        except Exception as e:
            print(f"Error loading existing database: {e}")
            # If corrupted, start fresh but keep audio files
    
    # Create demo user if none exists
    if not db["users"]:
        demo_user = {
            "id": str(uuid.uuid4()),
            "username": "demo",
            "email": "demo@spotify.com",
            "password": "demo123",
            "favorite_songs": [],
            "playlists": [],
            "created_at": datetime.now().isoformat(),
            "last_login": datetime.now().isoformat()
        }
        db["users"].append(demo_user)
        db["current_user"] = demo_user["id"]
    
    # Scan audio folder and update songs
    audio_files = scan_audio_folder()
    
    # Create a map of existing songs by filename for quick lookup
    existing_songs_by_file = {song['audio_file']: song for song in db["songs"]}
    
    new_songs = []
    updated_songs = 0
    
    for i, audio_info in enumerate(audio_files):
        if audio_info['filename'] in existing_songs_by_file:
            # Update existing song if needed
            existing_song = existing_songs_by_file[audio_info['filename']]
            # Update metadata if title/artist changed
            if (existing_song.get('title') != audio_info['title'] or 
                existing_song.get('artist') != audio_info['artist']):
                existing_song.update({
                    'title': audio_info['title'],
                    'artist': audio_info['artist'],
                    'album': audio_info['album'],
                    'genre': audio_info['genre'],
                    'duration': audio_info.get('duration', existing_song.get('duration', 180))
                })
                updated_songs += 1
        else:
            # Add new song
            song_id = str(uuid.uuid4())
            
            new_song = {
                "id": song_id,
                "title": audio_info['title'],
                "artist": audio_info['artist'],
                "album": audio_info['album'],
                "duration": audio_info['duration'],
                "genre": audio_info['genre'],
                "year": audio_info['year'],
                "plays": 0,
                "audio_file": audio_info['filename'],
                "cover_image": generate_default_cover(audio_info['artist'], audio_info['title']),
                "added_at": datetime.now().isoformat(),
                "likes": 0,
                "file_size": audio_info.get('size', 0)
            }
            db["songs"].append(new_song)
            new_songs.append(new_song)
    
    # Create a default playlist with all songs if none exists
    if not db["playlists"] and db["songs"]:
        default_playlist = {
            "id": str(uuid.uuid4()),
            "name": "All Songs",
            "description": "All songs from your audio folder",
            "owner_id": db["current_user"],
            "songs": [song["id"] for song in db["songs"][:50]],  # First 50 songs
            "cover_image": "https://images.unsplash.com/photo-1470225620780-dba8ba36b745?w=300&h=300&fit=crop",
            "created_at": datetime.now().isoformat(),
            "is_public": True,
            "type": "system"
        }
        db["playlists"].append(default_playlist)
        
        # Add playlist to demo user
        demo_user = next((u for u in db["users"] if u["id"] == db["current_user"]), None)
        if demo_user:
            demo_user["playlists"].append(default_playlist["id"])
    
    # Create genre-based playlists
    if db["songs"]:
        # Group songs by genre
        songs_by_genre = {}
        for song in db["songs"]:
            genre = song.get('genre', 'Other')
            if genre not in songs_by_genre:
                songs_by_genre[genre] = []
            songs_by_genre[genre].append(song['id'])
        
        # Create playlists for genres with at least 3 songs
        for genre, song_ids in songs_by_genre.items():
            if len(song_ids) >= 3 and genre != 'Other':
                playlist_name = f"{genre} Mix"
                # Check if playlist already exists
                if not any(p['name'] == playlist_name for p in db["playlists"]):
                    genre_playlist = {
                        "id": str(uuid.uuid4()),
                        "name": playlist_name,
                        "description": f"Best of {genre} music",
                        "owner_id": db["current_user"],
                        "songs": song_ids[:20],  # Max 20 songs per genre playlist
                        "cover_image": f"https://via.placeholder.com/300x300/1DB954/ffffff?text={genre}",
                        "created_at": datetime.now().isoformat(),
                        "is_public": True,
                        "type": "genre"
                    }
                    db["playlists"].append(genre_playlist)
    
    # Save database
    try:
        with open(DB_FILE, 'w') as f:
            json.dump(db, f, indent=2, default=str)
    except Exception as e:
        print(f"Error saving database: {e}")
    
    return db, len(new_songs), updated_songs

# Initialize database
try:
    database, new_songs_count, updated_songs_count = init_database()
    print(f"✓ Database initialized")
    print(f"✓ Found {len(database['songs'])} songs in library")
    if new_songs_count > 0:
        print(f"✓ Added {new_songs_count} new songs")
    if updated_songs_count > 0:
        print(f"✓ Updated {updated_songs_count} songs")
except Exception as e:
    print(f"✗ Error initializing database: {e}")
    database = {
        "users": [],
        "songs": [],
        "playlists": [],
        "current_user": None
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/songs')
def get_songs():
    return jsonify(database["songs"])

@app.route('/api/songs/count')
def get_songs_count():
    return jsonify({"count": len(database["songs"])})

@app.route('/api/songs/recent')
def get_recent_songs():
    try:
        sorted_songs = sorted(database["songs"], 
                            key=lambda x: x.get('added_at', ''), 
                            reverse=True)[:20]
        return jsonify(sorted_songs)
    except:
        return jsonify([])

@app.route('/api/songs/popular')
def get_popular_songs():
    try:
        sorted_songs = sorted(database["songs"], 
                            key=lambda x: x.get('plays', 0), 
                            reverse=True)[:20]
        return jsonify(sorted_songs)
    except:
        return jsonify([])

@app.route('/api/songs/genre/<genre>')
def get_songs_by_genre(genre):
    try:
        genre_songs = [song for song in database["songs"] 
                      if genre.lower() in song.get('genre', '').lower()]
        return jsonify(genre_songs)
    except:
        return jsonify([])

@app.route('/api/song/<song_id>')
def get_song(song_id):
    try:
        song = next((s for s in database["songs"] if s["id"] == song_id), None)
        if song:
            # Increment play count
            song["plays"] = song.get("plays", 0) + 1
            save_database()
            return jsonify(song)
    except:
        pass
    return jsonify({"error": "Song not found"}), 404

@app.route('/api/song/<song_id>/like', methods=['POST'])
def like_song(song_id):
    try:
        song = next((s for s in database["songs"] if s["id"] == song_id), None)
        if song:
            song["likes"] = song.get("likes", 0) + 1
            save_database()
            return jsonify({"success": True, "likes": song["likes"]})
    except:
        pass
    return jsonify({"error": "Song not found"}), 404

@app.route('/api/playlists')
def get_playlists():
    try:
        user_id = database.get("current_user")
        if user_id:
            user_playlists = [p for p in database["playlists"] 
                            if p["owner_id"] == user_id or p.get("is_public", True)]
            return jsonify(user_playlists)
    except:
        pass
    return jsonify([])

@app.route('/api/playlist/<playlist_id>')
def get_playlist(playlist_id):
    try:
        playlist = next((p for p in database["playlists"] if p["id"] == playlist_id), None)
        if playlist:
            # Get full song details
            songs = []
            for song_id in playlist["songs"]:
                song = next((s for s in database["songs"] if s["id"] == song_id), None)
                if song:
                    songs.append(song)
            playlist["song_details"] = songs
            return jsonify(playlist)
    except:
        pass
    return jsonify({"error": "Playlist not found"}), 404

@app.route('/api/playlist/create', methods=['POST'])
def create_playlist():
    try:
        data = request.json
        user_id = database.get("current_user")
        
        if not user_id:
            return jsonify({"error": "Not logged in"}), 401
        
        new_playlist = {
            "id": str(uuid.uuid4()),
            "name": data.get("name", "New Playlist"),
            "description": data.get("description", ""),
            "owner_id": user_id,
            "songs": data.get("songs", []),
            "cover_image": data.get("cover_image", 
                                   "https://images.unsplash.com/photo-1511379938547-c1f69419868d?w=300&h=300&fit=crop"),
            "created_at": datetime.now().isoformat(),
            "is_public": data.get("is_public", True),
            "type": "user"
        }
        
        database["playlists"].append(new_playlist)
        
        # Add to user's playlists
        user = next((u for u in database["users"] if u["id"] == user_id), None)
        if user:
            if "playlists" not in user:
                user["playlists"] = []
            user["playlists"].append(new_playlist["id"])
        
        save_database()
        return jsonify(new_playlist)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/playlist/<playlist_id>/add', methods=['POST'])
def add_to_playlist(playlist_id):
    try:
        data = request.json
        song_id = data.get("song_id")
        
        playlist = next((p for p in database["playlists"] if p["id"] == playlist_id), None)
        if playlist and song_id:
            if song_id not in playlist["songs"]:
                playlist["songs"].append(song_id)
                save_database()
                return jsonify({"success": True, "message": "Song added to playlist"})
        
        return jsonify({"error": "Failed to add song"}), 400
    except:
        return jsonify({"error": "Server error"}), 500

@app.route('/api/search')
def search():
    try:
        query = request.args.get('q', '').lower()
        
        if not query or len(query) < 2:
            return jsonify({"songs": [], "playlists": [], "artists": []})
        
        results = {
            "songs": [],
            "playlists": [],
            "artists": []
        }
        
        # Search songs
        for song in database["songs"]:
            if (query in song["title"].lower() or 
                query in song["artist"].lower() or 
                query in song["album"].lower() or 
                query in song.get("genre", "").lower()):
                results["songs"].append(song)
        
        # Search playlists
        for playlist in database["playlists"]:
            if (query in playlist["name"].lower() or 
                query in playlist.get("description", "").lower()):
                results["playlists"].append(playlist)
        
        # Get unique artists
        artist_set = set()
        for song in results["songs"]:
            artist_set.add(song["artist"])
        
        # Create artist objects
        for artist in artist_set:
            artist_songs = [s for s in database["songs"] if s["artist"] == artist]
            results["artists"].append({
                "name": artist,
                "song_count": len(artist_songs),
                "popular_song": max(artist_songs, key=lambda x: x.get("plays", 0)) if artist_songs else None
            })
        
        return jsonify(results)
    except:
        return jsonify({"songs": [], "playlists": [], "artists": []})

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.json
        username = data.get("username")
        password = data.get("password")
        
        user = next((u for u in database["users"] 
                    if u["username"] == username and u["password"] == password), None)
        
        if user:
            database["current_user"] = user["id"]
            user["last_login"] = datetime.now().isoformat()
            save_database()
            return jsonify({
                "success": True,
                "user": {
                    "id": user["id"],
                    "username": user["username"],
                    "email": user["email"]
                }
            })
        
        return jsonify({"error": "Invalid credentials"}), 401
    except:
        return jsonify({"error": "Server error"}), 500

@app.route('/api/register', methods=['POST'])
def register():
    try:
        data = request.json
        username = data.get("username")
        email = data.get("email")
        password = data.get("password")
        
        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400
        
        # Check if user exists
        if any(u["username"] == username for u in database["users"]):
            return jsonify({"error": "Username already exists"}), 400
        
        new_user = {
            "id": str(uuid.uuid4()),
            "username": username,
            "email": email or "",
            "password": password,
            "favorite_songs": [],
            "playlists": [],
            "created_at": datetime.now().isoformat(),
            "last_login": datetime.now().isoformat()
        }
        
        database["users"].append(new_user)
        database["current_user"] = new_user["id"]
        save_database()
        
        return jsonify({
            "success": True,
            "user": {
                "id": new_user["id"],
                "username": new_user["username"],
                "email": new_user["email"]
            }
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/current-user')
def get_current_user():
    try:
        user_id = database.get("current_user")
        if user_id:
            user = next((u for u in database["users"] if u["id"] == user_id), None)
            if user:
                return jsonify({
                    "id": user["id"],
                    "username": user["username"],
                    "email": user["email"],
                    "favorite_songs": user.get("favorite_songs", []),
                    "playlists": user.get("playlists", [])
                })
    except:
        pass
    return jsonify({"id": None, "username": "Guest"})

@app.route('/api/user/favorites', methods=['POST'])
def toggle_favorite():
    try:
        data = request.json
        song_id = data.get("song_id")
        user_id = database.get("current_user")
        
        if not user_id:
            return jsonify({"error": "Not logged in"}), 401
        
        user = next((u for u in database["users"] if u["id"] == user_id), None)
        if user and song_id:
            favorites = user.get("favorite_songs", [])
            if song_id in favorites:
                favorites.remove(song_id)
                is_favorite = False
            else:
                favorites.append(song_id)
                is_favorite = True
            
            user["favorite_songs"] = favorites
            save_database()
            
            return jsonify({
                "success": True,
                "is_favorite": is_favorite,
                "favorites": favorites
            })
        
        return jsonify({"error": "Failed to update favorites"}), 400
    except:
        return jsonify({"error": "Server error"}), 500

@app.route('/api/stats')
def get_stats():
    try:
        total_songs = len(database["songs"])
        total_playlists = len(database["playlists"])
        total_plays = sum(song.get("plays", 0) for song in database["songs"])
        total_duration = sum(song.get("duration", 0) for song in database["songs"])
        
        # Get top artists
        artist_counts = {}
        for song in database["songs"]:
            artist = song["artist"]
            artist_counts[artist] = artist_counts.get(artist, 0) + 1
        
        top_artists = sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        # Get genres
        genre_counts = {}
        for song in database["songs"]:
            genre = song.get("genre", "Unknown")
            genre_counts[genre] = genre_counts.get(genre, 0) + 1
        
        return jsonify({
            "total_songs": total_songs,
            "total_playlists": total_playlists,
            "total_plays": total_plays,
            "total_duration_minutes": int(total_duration / 60),
            "top_artists": [{"name": name, "count": count} for name, count in top_artists],
            "genres": [{"name": name, "count": count} for name, count in genre_counts.items()]
        })
    except:
        return jsonify({
            "total_songs": 0,
            "total_playlists": 0,
            "total_plays": 0,
            "total_duration_minutes": 0,
            "top_artists": [],
            "genres": []
        })

@app.route('/api/refresh')
def refresh_library():
    try:
        global database
        database, new_count, updated_count = init_database()
        return jsonify({
            "success": True,
            "message": f"Library refreshed. Found {len(database['songs'])} songs ({new_count} new, {updated_count} updated)."
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/static/audio/<filename>')
def serve_audio(filename):
    try:
        return send_from_directory(AUDIO_FOLDER, filename)
    except:
        return jsonify({"error": "File not found"}), 404

@app.route('/api/upload-audio', methods=['POST'])
def upload_audio():
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        allowed_extensions = ['.mp3', '.wav', '.ogg', '.m4a', '.flac']
        if not any(file.filename.lower().endswith(ext) for ext in allowed_extensions):
            return jsonify({"error": "Invalid file type. Only audio files allowed."}), 400
        
        # Save file
        filename = file.filename
        filepath = os.path.join(AUDIO_FOLDER, filename)
        file.save(filepath)
        
        # Refresh database to include new file
        global database
        database, _, _ = init_database()
        
        return jsonify({
            "success": True,
            "message": "File uploaded successfully",
            "filename": filename
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def save_database():
    try:
        with open(DB_FILE, 'w') as f:
            json.dump(database, f, indent=2, default=str)
    except Exception as e:
        print(f"Error saving database: {e}")

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response

if __name__ == '__main__':
    print("=" * 60)
    print("🎵 SPOTIFY CLONE - LOCAL MUSIC PLAYER")
    print("=" * 60)
    print(f"📁 Audio folder: {AUDIO_FOLDER}/")
    print(f"🎶 Total songs: {len(database['songs'])}")
    print(f"📋 Total playlists: {len(database['playlists'])}")
    print(f"👤 Current user: {database.get('current_user', 'None')}")
    print("\n📝 HOW TO USE:")
    print(f"1. Add your MP3 files to: {AUDIO_FOLDER}/")
    print("2. Best naming format: 'Artist - Song Title.mp3'")
    print("3. For Indian music: 'Arijit Singh - Tum Hi Ho.mp3'")
    print("4. For Punjabi music: 'Diljit Dosanjh - Born to Shine.mp3'")
    print("5. For Bollywood: 'A.R. Rahman - Jai Ho.mp3'")
    print("\n🌐 Access at: http://localhost:5000")
    print("=" * 60)
    
    # Check if audio folder has files
    try:
        audio_files = [f for f in os.listdir(AUDIO_FOLDER) if f.lower().endswith(('.mp3', '.wav', '.ogg', '.m4a', '.flac'))]
        if audio_files:
            print(f"\n📂 Found audio files: {len(audio_files)}")
            for i, f in enumerate(audio_files[:5]):  # Show first 5
                print(f"   {i+1}. {f}")
            if len(audio_files) > 5:
                print(f"   ... and {len(audio_files) - 5} more")
        else:
            print(f"\n⚠️  No audio files found in {AUDIO_FOLDER}/")
            print("   Add some MP3 files to get started!")
    except:
        print(f"\n⚠️  Could not scan {AUDIO_FOLDER}/ folder")
    
    print("=" * 60)
    
    app.run(debug=True, port=5000)