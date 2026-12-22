/**
 * V2X Alerts — displays alert cards, handles audio, critical fullscreen takeover.
 */

const ANIMAL_ICONS = {
    elephant: '🐘',
    tiger_leopard: '🐅',
    gaur: '🐃',
    deer: '🦌',
    wild_boar: '🐗',
    sloth_bear: '🐻',
    monkey: '🐒',
    peacock: '🦚',
    reptile: '🐍',
};

const MAX_VISIBLE_ALERTS = 15;
let activeAlerts = [];
let criticalTimeout = null;

// ── Audio System (Web Audio API beep tones) ──────
let audioCtx = null;

function getAudioContext() {
    if (!audioCtx) {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    return audioCtx;
}

function playBeep(frequency, duration, repeat = 1, interval = 200) {
    const ctx = getAudioContext();
    let time = ctx.currentTime;

    for (let i = 0; i < repeat; i++) {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.type = 'sine';
        osc.frequency.setValueAtTime(frequency, time);
        gain.gain.setValueAtTime(0.3, time);
        gain.gain.exponentialRampToValueAtTime(0.001, time + duration / 1000);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start(time);
        osc.stop(time + duration / 1000);

        time += (duration + interval) / 1000;
    }
}

function playAlertSound(level) {
    try {
        switch (level) {
            case 'critical':
                playBeep(880, 200, 5, 100);
                break;
            case 'high':
                playBeep(660, 250, 3, 150);
                break;
            case 'medium':
                playBeep(440, 300, 2, 200);
                break;
            case 'low':
                playBeep(330, 400, 1, 0);
                break;
        }
    } catch (e) {
        console.warn('Audio playback failed:', e);
    }
}

// ── Alert Card Rendering ─────────────────────────

function createAlertCard(alert) {
    const icon = ANIMAL_ICONS[alert.animal] || '🦠';
    const riskClass = alert.risk_level.toLowerCase();
    const timeStr = new Date(alert.timestamp).toLocaleTimeString();
    const distStr = alert.distance_m ? `${alert.distance_m}m` : '—';
    const confStr = `${(alert.confidence * 100).toFixed(0)}%`;
    const riskColor = alert.risk_color || '#ffd600';

    const card = document.createElement('div');
    card.className = `alert-card ${riskClass}`;
    card.id = `alert-${alert.alert_id}`;
    card.innerHTML = `
        <div class="alert-header">
            <div class="alert-animal">
                <span class="alert-animal-icon">${icon}</span>
                <span class="alert-animal-name">${alert.animal_display || alert.animal}</span>
            </div>
            <span class="alert-risk-badge ${riskClass}">${alert.risk_level}</span>
        </div>
        <div class="alert-message">${alert.message}</div>
        <div class="alert-meta">
            <span>📍 ${distStr}</span>
            <span>⏱️ ${timeStr}</span>
            <span>🎯 ${confStr}</span>
            <span>🛣️ ${alert.lane || 'center'}</span>
        </div>
        <div class="alert-progress">
            <div class="alert-progress-bar" style="background:${riskColor};"></div>
        </div>
        <div class="alert-actions">
            <button class="btn btn-secondary" onclick="acknowledgeAlert(${alert.alert_id})">✓ Acknowledge</button>
            <button class="btn btn-secondary" onclick="dismissAlert(${alert.alert_id})">✕ Dismiss</button>
        </div>
    `;

    return card;
}

function addAlert(alert) {
    const list = document.getElementById('alertList');
    const noAlerts = document.getElementById('noAlerts');

    if (noAlerts) noAlerts.style.display = 'none';

    const card = createAlertCard(alert);
    list.insertBefore(card, list.firstChild);

    activeAlerts.unshift(alert);

    // Trim excess alerts
    while (list.children.length > MAX_VISIBLE_ALERTS) {
        list.removeChild(list.lastChild);
    }
    if (activeAlerts.length > MAX_VISIBLE_ALERTS) {
        activeAlerts = activeAlerts.slice(0, MAX_VISIBLE_ALERTS);
    }

    // Update badge
    const badge = document.getElementById('alertCountBadge');
    if (badge) badge.textContent = activeAlerts.length;

    // Auto-dismiss after 30s
    setTimeout(() => {
        const el = document.getElementById(`alert-${alert.alert_id}`);
        if (el) {
            el.style.opacity = '0.3';
            el.style.transform = 'translateX(20px)';
            setTimeout(() => el.remove(), 500);
        }
    }, 30000);
}

function dismissAlert(alertId) {
    const el = document.getElementById(`alert-${alertId}`);
    if (el) {
        el.style.transition = 'all 0.3s';
        el.style.opacity = '0';
        el.style.transform = 'translateX(40px)';
        setTimeout(() => el.remove(), 300);
    }
    activeAlerts = activeAlerts.filter(a => a.alert_id !== alertId);
    const badge = document.getElementById('alertCountBadge');
    if (badge) badge.textContent = activeAlerts.length;
}

async function acknowledgeAlert(alertId) {
    try {
        await fetch(`/api/alerts/${alertId}/acknowledge`, { method: 'POST' });
        dismissAlert(alertId);
    } catch (e) {
        console.error('Failed to acknowledge:', e);
    }
}

// ── Critical Alert Fullscreen ────────────────────

function showCriticalOverlay(alert) {
    const overlay = document.getElementById('criticalOverlay');
    const title = document.getElementById('criticalTitle');
    const message = document.getElementById('criticalMessage');
    const distance = document.getElementById('criticalDistance');

    const icon = ANIMAL_ICONS[alert.animal] || '⚠️';
    title.textContent = `${icon} ${(alert.animal_display || alert.animal).toUpperCase()} DETECTED`;
    message.textContent = alert.message;
    distance.textContent = alert.distance_m ? `~${alert.distance_m}m ahead` : 'Distance unknown';

    overlay.classList.remove('hidden');

    // Auto-dismiss after 8s
    if (criticalTimeout) clearTimeout(criticalTimeout);
    criticalTimeout = setTimeout(dismissCritical, 8000);
}

function dismissCritical() {
    const overlay = document.getElementById('criticalOverlay');
    overlay.classList.add('hidden');
    if (criticalTimeout) {
        clearTimeout(criticalTimeout);
        criticalTimeout = null;
    }
}

// ── Detection Table ──────────────────────────────

function addDetectionRow(alert) {
    const tbody = document.getElementById('detectionTableBody');
    if (!tbody) return;

    // Remove "no detections" placeholder
    if (tbody.children.length === 1 && tbody.children[0].cells?.length === 1) {
        tbody.innerHTML = '';
    }

    const tr = document.createElement('tr');
    const timeStr = new Date(alert.timestamp).toLocaleTimeString();
    const confPercent = (alert.confidence * 100).toFixed(0);
    const riskClass = alert.risk_level.toLowerCase();
    const icon = ANIMAL_ICONS[alert.animal] || '🦠';

    tr.innerHTML = `
        <td class="text-mono">${timeStr}</td>
        <td>${icon} ${alert.animal_display || alert.animal}</td>
        <td>
            ${confPercent}%
            <span class="confidence-bar">
                <span class="confidence-bar-fill" style="width:${confPercent}%; background: var(--risk-${riskClass})"></span>
            </span>
        </td>
        <td><span class="alert-risk-badge ${riskClass}" style="font-size:0.65rem;">${alert.risk_level}</span></td>
    `;

    tbody.insertBefore(tr, tbody.firstChild);

    // Keep max 50 rows
    while (tbody.children.length > 50) {
        tbody.removeChild(tbody.lastChild);
    }
}

// ── Handle Incoming Alerts ───────────────────────

function handleV2XAlert(data) {
    // Play audio
    playAlertSound(data.audio_alert || 'medium');

    // Add to alert list
    addAlert(data);

    // Add to detection table
    addDetectionRow(data);

    // Critical fullscreen takeover
    if (data.risk_level === 'CRITICAL') {
        showCriticalOverlay(data);
    }

    // Update stats
    if (typeof updateStatsFromAlert === 'function') {
        updateStatsFromAlert(data);
    }
}

// ── Load Historical Alerts on Page Init ──────────

async function loadHistoricalAlerts() {
    try {
        const res = await fetch('/api/alerts?limit=15&hours=24');
        const data = await res.json();

        if (data.alerts && data.alerts.length > 0) {
            const list = document.getElementById('alertList');
            const noAlerts = document.getElementById('noAlerts');
            if (noAlerts) noAlerts.style.display = 'none';

            // Render in chronological order (oldest first so newest ends up on top)
            const sorted = data.alerts.slice().reverse();
            sorted.forEach(alert => {
                // Map DB alert format to WebSocket alert format
                const mapped = {
                    alert_id: alert.id,
                    detection_id: alert.detection_id,
                    timestamp: alert.created_at,
                    animal: alert.detection ? alert.detection.animal_class : 'unknown',
                    animal_display: alert.detection
                        ? alert.detection.animal_class.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
                        : 'Unknown',
                    confidence: alert.detection ? alert.detection.confidence : 0,
                    risk_level: alert.risk_level,
                    risk_color: getRiskColor(alert.risk_level),
                    distance_m: alert.distance_estimate,
                    lane: alert.lane_direction,
                    message: alert.message,
                    audio_alert: alert.audio_type,
                    priority: getRiskPriority(alert.risk_level),
                };

                // Render card silently (no audio, no critical overlay)
                const card = createAlertCard(mapped);
                list.insertBefore(card, list.firstChild);
                activeAlerts.unshift(mapped);
            });

            // Trim excess
            while (list.children.length > MAX_VISIBLE_ALERTS) {
                list.removeChild(list.lastChild);
            }
            if (activeAlerts.length > MAX_VISIBLE_ALERTS) {
                activeAlerts = activeAlerts.slice(0, MAX_VISIBLE_ALERTS);
            }

            // Update badge
            const badge = document.getElementById('alertCountBadge');
            if (badge) badge.textContent = activeAlerts.length;

            console.log(`Loaded ${data.alerts.length} historical alerts.`);
        }
    } catch (e) {
        console.warn('Failed to load historical alerts:', e);
    }
}

function getRiskColor(level) {
    const colors = {
        CRITICAL: '#ff1744',
        HIGH: '#ff9100',
        MEDIUM: '#ffd600',
        LOW: '#69f0ae',
    };
    return colors[level] || '#ffd600';
}

function getRiskPriority(level) {
    const priorities = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1 };
    return priorities[level] || 1;
}

// Enable audio on first user interaction (browser requirement)
document.addEventListener('click', () => {
    getAudioContext();
}, { once: true });
