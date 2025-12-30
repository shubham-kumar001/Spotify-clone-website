// Global variables
let currentUser = null;
let currentSong = null;
let isPlaying = false;
let queue = [];
let currentQueueIndex = 0;
let audioContext = null;
let audioAnalyser = null;

// DOM Elements
const audioPlayer = document.getElementById('audio-player');
const playBtn = document.getElementById('play-btn');
const prevBtn = document.getElementById('prev-btn');
const nextBtn = document.getElementById('next-btn');
const progressBar = document.getElementById('progress-bar');
const currentTimeSpan = document.getElementById('current-time');
const totalTimeSpan = document.getElementById('total-time');
const volumeSlider = document.getElementById('volume-slider');
const shuffleBtn = document.getElementById('shuffle-btn');
const repeatBtn = document.getElementById('repeat-btn');
const likeBtn = document.getElementById('like-btn');
const nowPlayingImg = document.getElementById('now-playing-img');
const nowPlayingTitle = document.getElementById('now-playing-title');
const nowPlayingArtist = document.getElementById('now-playing-artist');

// Initialize
document.addEventListener('DOMContentLoaded', async () => {
    await loadCurrentUser();
    await loadLibraryStats();
    await loadSongs();
    await loadPlaylists();
    setupEventListeners();
    
    // Auto-refresh library every 30 seconds (for new files)
    setInterval(async () => {
        await refreshLibrary();
    }, 30000);
});

async function loadCurrentUser() {
    try {
        const response = await fetch('/api/current-user');
        const user = await response.json();
        if (user.id) {
            currentUser = user;
            updateUserUI(user);
        }
    } catch (error) {
        console.error('Error loading user:', error);
    }
}

function updateUserUI(user) {
    const usernameSpan = document.getElementById('username');
    if (user.username && user.username !== 'Guest') {
        usernameSpan.textContent = user.username;
        document.getElementById('user-profile').innerHTML = `
            <div class="user-info">
                <i class="fas fa-user-circle"></i>
                <span>${user.username}</span>
            </div>
        `;
    }
}

async function loadLibraryStats() {
    try {
        const response = await fetch('/api/stats');
        const stats = await response.json();
        
        // Display stats in a hidden div or console
        console.log('Library Stats:', stats);
        
        // Update stats in UI if you have elements for them
        const statsElement = document.getElementById('stats-display');
        if (statsElement) {
            statsElement.innerHTML = `
                <small>${stats.total_songs} songs • ${stats.total_playlists} playlists • ${stats.total_plays} plays</small>
            `;
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

async function loadSongs() {
    try {
        const [allResponse, popularResponse] = await Promise.all([
            fetch('/api/songs'),
            fetch('/api/songs/popular')
        ]);
        
        const allSongs = await allResponse.json();
        const popularSongs = await popularResponse.json();
        
        displaySongs(allSongs, 'all-songs-grid');
        displaySongs(popularSongs.slice(0, 10), 'popular-songs-grid');
        displaySongs(allSongs.slice(0, 6), 'recent-songs-grid');
        
        // Group by genre
        const songsByGenre = groupByGenre(allSongs);
        displayGenres(songsByGenre);
        
    } catch (error) {
        console.error('Error loading songs:', error);
        showError('Failed to load songs. Check console for details.');
    }
}

function displaySongs(songs, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;
    
    if (songs.length === 0) {
        container.innerHTML = '<div class="empty-state">No songs found. Add MP3 files to the static/audio/ folder.</div>';
        return;
    }
    
    container.innerHTML = songs.map(song => `
        <div class="song-card" 
             onclick="playSong('${song.id}')"
             ondblclick="addToQueue('${song.id}')"
             data-song-id="${song.id}">
            <div class="song-card-image">
                <img src="${song.cover_image}" alt="${song.title}" 
                     onerror="this.src='https://via.placeholder.com/300/1DB954/ffffff?text=Music'">
                <div class="play-overlay" onclick="event.stopPropagation(); playSong('${song.id}')">
                    <i class="fas fa-play"></i>
                </div>
                <button class="more-btn" onclick="event.stopPropagation(); showSongOptions('${song.id}')">
                    <i class="fas fa-ellipsis-h"></i>
                </button>
            </div>
            <div class="song-card-info">
                <h4>${song.title}</h4>
                <p>${song.artist}</p>
                <div class="song-stats">
                    <span><i class="far fa-play-circle"></i> ${song.plays || 0}</span>
                    <span><i class="far fa-clock"></i> ${formatDuration(song.duration)}</span>
                </div>
            </div>
        </div>
    `).join('');
}

function groupByGenre(songs) {
    const genres = {};
    songs.forEach(song => {
        const genre = song.genre || 'Unknown';
        if (!genres[genre]) {
            genres[genre] = [];
        }
        genres[genre].push(song);
    });
    return genres;
}

function displayGenres(genres) {
    const container = document.getElementById('genres-grid');
    if (!container) return;
    
    container.innerHTML = Object.entries(genres).map(([genre, songs]) => `
        <div class="genre-card" onclick="loadGenre('${genre}')">
            <div class="genre-color" style="background: ${getGenreColor(genre)}"></div>
            <h3>${genre}</h3>
            <p>${songs.length} songs</p>
        </div>
    `).join('');
}

function getGenreColor(genre) {
    const colors = {
        'Pop': '#FF6B6B',
        'Rock': '#4ECDC4',
        'Hiphop': '#45B7D1',
        'Electronic': '#96CEB4',
        'Jazz': '#FECA57',
        'Classical': '#FF9FF3',
        'Indie': '#54A0FF',
        'Unknown': '#5F27CD'
    };
    return colors[genre] || '#1DB954';
}

async function loadPlaylists() {
    try {
        const response = await fetch('/api/playlists');
        const playlists = await response.json();
        
        const container = document.getElementById('playlists-grid');
        if (!container) return;
        
        if (playlists.length === 0) {
            container.innerHTML = '<div class="empty-state">No playlists yet. Create one!</div>';
            return;
        }
        
        container.innerHTML = playlists.map(playlist => `
            <div class="playlist-card" onclick="loadPlaylist('${playlist.id}')">
                <div class="playlist-image">
                    <img src="${playlist.cover_image}" alt="${playlist.name}"
                         onerror="this.src='https://via.placeholder.com/300/282828/ffffff?text=Playlist'">
                    <div class="playlist-overlay">
                        <i class="fas fa-play"></i>
                    </div>
                </div>
                <div class="playlist-info">
                    <h4>${playlist.name}</h4>
                    <p>${playlist.songs.length} songs</p>
                    <p class="playlist-desc">${playlist.description || ''}</p>
                </div>
            </div>
        `).join('');
        
        // Update sidebar playlists
        updateSidebarPlaylists(playlists);
        
    } catch (error) {
        console.error('Error loading playlists:', error);
    }
}

function updateSidebarPlaylists(playlists) {
    const sidebarList = document.getElementById('sidebar-playlists');
    if (!sidebarList) return;
    
    sidebarList.innerHTML = playlists.map(playlist => `
        <li onclick="loadPlaylist('${playlist.id}')">
            <i class="fas fa-list"></i>
            <span>${playlist.name}</span>
        </li>
    `).join('');
}

// Audio Player Functions
async function playSong(songId) {
    try {
        const response = await fetch(`/api/song/${songId}`);
        const song = await response.json();
        
        if (!song) {
            showError('Song not found');
            return;
        }
        
        currentSong = song;
        
        // Update audio source
        const audioUrl = `/static/audio/${encodeURIComponent(song.audio_file)}`;
        audioPlayer.src = audioUrl;
        
        // Update UI
        updateNowPlaying(song);
        
        // Play the audio
        await audioPlayer.play();
        isPlaying = true;
        playBtn.innerHTML = '<i class="fas fa-pause"></i>';
        
        // Update queue if needed
        if (!queue.includes(songId)) {
            queue.push(songId);
        }
        currentQueueIndex = queue.indexOf(songId);
        
        // Update like button
        updateLikeButton();
        
    } catch (error) {
        console.error('Error playing song:', error);
        showError('Could not play song. Make sure the audio file exists.');
    }
}

function updateNowPlaying(song) {
    nowPlayingImg.src = song.cover_image;
    nowPlayingTitle.textContent = song.title;
    nowPlayingArtist.textContent = song.artist;
    
    // Set total time
    totalTimeSpan.textContent = formatDuration(song.duration);
    
    // Update page title
    document.title = `${song.title} • ${song.artist} - Spotify Clone`;
}

function togglePlay() {
    if (!currentSong) {
        showError('No song selected');
        return;
    }
    
    if (isPlaying) {
        audioPlayer.pause();
        playBtn.innerHTML = '<i class="fas fa-play"></i>';
    } else {
        audioPlayer.play();
        playBtn.innerHTML = '<i class="fas fa-pause"></i>';
    }
    isPlaying = !isPlaying;
}

function playNext() {
    if (queue.length === 0) return;
    
    currentQueueIndex = (currentQueueIndex + 1) % queue.length;
    playSong(queue[currentQueueIndex]);
}

function playPrev() {
    if (queue.length === 0) return;
    
    currentQueueIndex = (currentQueueIndex - 1 + queue.length) % queue.length;
    playSong(queue[currentQueueIndex]);
}

function toggleShuffle() {
    shuffleBtn.classList.toggle('active');
    if (shuffleBtn.classList.contains('active')) {
        // Shuffle the queue
        shuffleArray(queue);
        currentQueueIndex = 0;
    }
}

function toggleRepeat() {
    repeatBtn.classList.toggle('active');
    audioPlayer.loop = repeatBtn.classList.contains('active');
}

async function toggleLike() {
    if (!currentSong || !currentUser) {
        showLoginPrompt();
        return;
    }
    
    try {
        const response = await fetch('/api/user/favorites', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ song_id: currentSong.id })
        });
        
        const result = await response.json();
        if (result.success) {
            likeBtn.classList.toggle('liked', result.is_favorite);
            likeBtn.innerHTML = result.is_favorite ? 
                '<i class="fas fa-heart"></i>' : 
                '<i class="far fa-heart"></i>';
        }
    } catch (error) {
        console.error('Error toggling like:', error);
    }
}

function updateLikeButton() {
    if (!currentSong || !currentUser) {
        likeBtn.innerHTML = '<i class="far fa-heart"></i>';
        likeBtn.classList.remove('liked');
        return;
    }
    
    // Check if song is in user's favorites
    const isLiked = currentUser.favorite_songs && 
                    currentUser.favorite_songs.includes(currentSong.id);
    
    likeBtn.classList.toggle('liked', isLiked);
    likeBtn.innerHTML = isLiked ? 
        '<i class="fas fa-heart"></i>' : 
        '<i class="far fa-heart"></i>';
}

// Progress and Volume
function updateProgress() {
    if (!audioPlayer.duration) return;
    
    const progress = (audioPlayer.currentTime / audioPlayer.duration) * 100;
    progressBar.value = progress;
    currentTimeSpan.textContent = formatDuration(audioPlayer.currentTime);
}

function seekAudio(value) {
    if (!audioPlayer.duration) return;
    
    const time = (value / 100) * audioPlayer.duration;
    audioPlayer.currentTime = time;
}

function updateVolume() {
    audioPlayer.volume = volumeSlider.value / 100;
}

// Utility Functions
function formatDuration(seconds) {
    if (!seconds) return '0:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function shuffleArray(array) {
    for (let i = array.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [array[i], array[j]] = [array[j], array[i]];
    }
    return array;
}

function showSongOptions(songId) {
    // Create a context menu
    const menu = document.createElement('div');
    menu.className = 'context-menu';
    menu.innerHTML = `
        <button onclick="addToQueue('${songId}')"><i class="fas fa-plus"></i> Add to Queue</button>
        <button onclick="createPlaylistWithSong('${songId}')"><i class="fas fa-list"></i> Add to Playlist</button>
        <button onclick="downloadSong('${songId}')"><i class="fas fa-download"></i> Download</button>
    `;
    
    // Position and show menu
    menu.style.position = 'absolute';
    menu.style.zIndex = '1000';
    document.body.appendChild(menu);
    
    // Remove menu when clicking elsewhere
    setTimeout(() => {
        document.addEventListener('click', function removeMenu() {
            menu.remove();
            document.removeEventListener('click', removeMenu);
        });
    }, 100);
}

async function createPlaylistWithSong(songId) {
    const name = prompt('Enter playlist name:');
    if (!name) return;
    
    try {
        const response = await fetch('/api/playlist/create', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                name: name,
                songs: [songId],
                description: 'Created from song'
            })
        });
        
        const playlist = await response.json();
        alert(`Playlist "${playlist.name}" created!`);
        loadPlaylists();
    } catch (error) {
        console.error('Error creating playlist:', error);
        alert('Failed to create playlist');
    }
}

async function refreshLibrary() {
    try {
        const response = await fetch('/api/refresh');
        const result = await response.json();
        if (result.success) {
            await loadSongs();
            console.log(result.message);
        }
    } catch (error) {
        console.error('Error refreshing library:', error);
    }
}

function showError(message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.textContent = message;
    errorDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: #FF6B6B;
        color: white;
        padding: 10px 20px;
        border-radius: 5px;
        z-index: 1000;
    `;
    document.body.appendChild(errorDiv);
    setTimeout(() => errorDiv.remove(), 3000);
}

function showLoginPrompt() {
    if (confirm('Please login to use this feature. Login now?')) {
        showLoginModal();
    }
}

// Setup event listeners
function setupEventListeners() {
    // Audio events
    audioPlayer.addEventListener('timeupdate', updateProgress);
    audioPlayer.addEventListener('ended', playNext);
    audioPlayer.addEventListener('error', () => {
        showError('Error playing audio. File may be missing or corrupted.');
    });
    
    // Player controls
    playBtn.addEventListener('click', togglePlay);
    prevBtn.addEventListener('click', playPrev);
    nextBtn.addEventListener('click', playNext);
    shuffleBtn.addEventListener('click', toggleShuffle);
    repeatBtn.addEventListener('click', toggleRepeat);
    likeBtn.addEventListener('click', toggleLike);
    
    // Progress and volume
    progressBar.addEventListener('input', (e) => seekAudio(e.target.value));
    volumeSlider.addEventListener('input', updateVolume);
    
    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        
        switch(e.code) {
            case 'Space':
                e.preventDefault();
                togglePlay();
                break;
            case 'ArrowRight':
                if (e.ctrlKey) playNext();
                break;
            case 'ArrowLeft':
                if (e.ctrlKey) playPrev();
                break;
            case 'KeyM':
                audioPlayer.muted = !audioPlayer.muted;
                break;
        }
    });
}

// Navigation
function showSection(sectionId) {
    ['home', 'search', 'library', 'playlists'].forEach(id => {
        document.getElementById(`${id}-section`).style.display = 
            id === sectionId ? 'block' : 'none';
    });
    
    // Update active nav
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.remove('active');
    });
    event.currentTarget.classList.add('active');
}

async function loadGenre(genre) {
    try {
        const response = await fetch(`/api/songs/genre/${genre}`);
        const songs = await response.json();
        
        // Show genre page
        document.getElementById('home-section').style.display = 'none';
        document.getElementById('genre-section').style.display = 'block';
        
        document.getElementById('genre-title').textContent = `${genre} Music`;
        document.getElementById('genre-songs-count').textContent = `${songs.length} songs`;
        
        const container = document.getElementById('genre-songs-grid');
        container.innerHTML = songs.map(song => `
            <div class="song-row" onclick="playSong('${song.id}')">
                <div class="song-row-info">
                    <img src="${song.cover_image}" alt="${song.title}">
                    <div>
                        <h4>${song.title}</h4>
                        <p>${song.artist}</p>
                    </div>
                </div>
                <div class="song-row-meta">
                    <span>${song.album}</span>
                    <span>${formatDuration(song.duration)}</span>
                    <button onclick="event.stopPropagation(); addToQueue('${song.id}')">
                        <i class="fas fa-plus"></i>
                    </button>
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Error loading genre:', error);
    }
}

// File upload
function uploadAudioFile() {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'audio/*';
    
    input.onchange = async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            const response = await fetch('/api/upload-audio', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            if (result.success) {
                alert(`File "${result.filename}" uploaded successfully!`);
                await refreshLibrary();
            } else {
                alert(`Error: ${result.error}`);
            }
        } catch (error) {
            console.error('Upload error:', error);
            alert('Upload failed');
        }
    };
    
    input.click();
}

// Initialize audio visualization (optional)
function initAudioVisualizer() {
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
        audioAnalyser = audioContext.createAnalyser();
        
        const source = audioContext.createMediaElementSource(audioPlayer);
        source.connect(audioAnalyser);
        audioAnalyser.connect(audioContext.destination);
    }
}

// Add this to playSong function to initialize visualizer
// initAudioVisualizer();