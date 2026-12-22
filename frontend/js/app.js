/**
 * V2X App — main initialization and global utilities.
 */

// ── Clock ────────────────────────────────────────
function updateClock() {
    const el = document.getElementById('headerClock');
    if (el) {
        const now = new Date();
        el.textContent = now.toLocaleTimeString('en-IN', { hour12: false });
    }
}

// ── Video Source Controls ────────────────────────

function setupSourceSelector() {
    const select = document.getElementById('sourceSelect');
    const customInput = document.getElementById('customSource');

    if (select) {
        select.addEventListener('change', () => {
            if (customInput) {
                customInput.style.display = select.value === 'custom' ? 'block' : 'none';
            }
        });
    }

    // Load available video files
    loadVideoSources();
}

async function loadVideoSources() {
    try {
        const res = await fetch('/api/video/sources');
        const data = await res.json();
        const select = document.getElementById('sourceSelect');
        if (!select) return;

        // Add video files as options
        if (data.video_files && data.video_files.length > 0) {
            const optgroup = document.createElement('optgroup');
            optgroup.label = '📂 Video Files';
            data.video_files.forEach(file => {
                const opt = document.createElement('option');
                opt.value = `${data.sample_dir}/${file}`;
                opt.textContent = `📹 ${file}`;
                optgroup.appendChild(opt);
            });
            select.insertBefore(optgroup, select.lastElementChild);
        }
    } catch (e) {
        console.warn('Failed to load video sources:', e);
    }
}

async function changeSource() {
    const select = document.getElementById('sourceSelect');
    const customInput = document.getElementById('customSource');
    let source = select.value;

    if (source === 'custom' && customInput) {
        source = customInput.value.trim();
        if (!source) {
            alert('Please enter a video path or RTSP URL.');
            return;
        }
    }

    try {
        const res = await fetch(`/api/video/source?source=${encodeURIComponent(source)}&fps=25`, {
            method: 'POST',
        });
        const data = await res.json();

        if (data.status === 'started') {
            // Refresh video feed
            const videoFeed = document.getElementById('videoFeed');
            const placeholder = document.getElementById('videoPlaceholder');
            if (videoFeed) {
                videoFeed.src = `/api/video/feed?t=${Date.now()}`;
                videoFeed.style.display = 'block';
            }
            if (placeholder) placeholder.style.display = 'none';
        } else {
            alert('Failed to start video source: ' + source);
        }
    } catch (e) {
        console.error('Failed to change source:', e);
        alert('Error changing video source.');
    }
}

function stopSource() {
    const videoFeed = document.getElementById('videoFeed');
    const placeholder = document.getElementById('videoPlaceholder');
    if (videoFeed) videoFeed.style.display = 'none';
    if (placeholder) placeholder.style.display = 'flex';
}

// ── Initialize Everything ────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 V2X Animal Detection System — Initializing...');

    // 1. Start clock
    updateClock();
    setInterval(updateClock, 1000);

    // 2. Connect WebSocket
    v2xSocket.connect();

    // 3. Register WebSocket handlers
    v2xSocket.on('V2X_ANIMAL_ALERT', handleV2XAlert);
    v2xSocket.on('CONNECTED', (data) => {
        console.log('✅ Connected to alert stream:', data.message);
    });
    v2xSocket.on('HEARTBEAT', (data) => {
        // Silent heartbeat received
    });

    // 4. Initialize dashboard
    initDashboard();

    // 5. Initialize map
    initMap();

    // 6. Setup video source controls
    setupSourceSelector();

    // 7. Set active nav link
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-links a').forEach(link => {
        link.classList.toggle('active', link.getAttribute('href') === currentPath);
    });

    console.log('✅ System initialized. Waiting for detections...');
});

// ── Error Boundary ───────────────────────────────
window.onerror = function(msg, url, lineNo, columnNo, error) {
    console.error('Global error:', msg, url, lineNo);
    return false;
};
