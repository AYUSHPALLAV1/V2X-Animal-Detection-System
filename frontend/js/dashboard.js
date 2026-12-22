/**
 * V2X Dashboard — stats counters, Chart.js charts, data fetching.
 */

let speciesChart = null;
let statsCache = {
    detectionsToday: 0,
    activeAlerts: 0,
    critical: 0,
    high: 0,
    activeZones: 0,
    topSpecies: '—',
};

// ── Species Doughnut Chart ───────────────────────

function initSpeciesChart() {
    const ctx = document.getElementById('speciesChart');
    if (!ctx) return;

    speciesChart = new Chart(ctx , {
        type: 'doughnut',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [
                    '#00d4ff', '#8b5cf6', '#10b981', '#ff9100',
                    '#ff1744', '#ffd600', '#06b6d4', '#f472b6', '#69f0ae'
                ],
                borderWidth: 0,
                hoverOffset: 8,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '65%',
            plugins: {
                legend: {
                    position: 'right',
                    labels: {
                        color: '#94a3b8',
                        font: { family: 'Inter', size: 11 },
                        padding: 10,
                        usePointStyle: true,
                        pointStyleWidth: 10,
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    titleFont: { family: 'Inter', weight: '600' },
                    bodyFont: { family: 'JetBrains Mono' },
                    borderColor: 'rgba(0, 212, 255, 0.2)',
                    borderWidth: 1,
                    cornerRadius: 8,
                    callbacks: {
                        label: (ctx) => ` ${ctx.label}: ${ctx.raw} (${ctx.dataset.data.length > 0 ?
                            ((ctx.raw / ctx.dataset.data.reduce((a, b) => a + b, 0)) * 100).toFixed(1) : 0}%)`
                    }
                }
            }
        }
    });
}

async function updateSpeciesChart() {
    try {
        const res = await fetch('/api/analytics/species?hours=720');
        const data = await res.json();

        if (speciesChart && data.length > 0) {
            const icons = {
                elephant: '🐘', tiger_leopard: '🐅', gaur: '🐃', deer: '🦌',
                wild_boar: '🐗', sloth_bear: '🐻', monkey: '🐒', peacock: '🦚', reptile: '🐍'
            };
            speciesChart.data.labels = data.map(d => `${icons[d.species] || '🦠'} ${d.species}`);
            speciesChart.data.datasets[0].data = data.map(d => d.count);
            speciesChart.update('none');
        }
    } catch (e) {
        console.warn('Failed to update species chart:', e);
    }
}

// ── Stats Counters ───────────────────────────────

async function fetchStats() {
    try {
        const res = await fetch('/api/analytics/summary');
        const data = await res.json();

        animateCounter('statDetectionsToday', statsCache.detectionsToday, data.detections_today);
        animateCounter('statActiveAlerts', statsCache.activeAlerts, data.critical_alerts + data.high_alerts);
        animateCounter('statCritical', statsCache.critical, data.critical_alerts);
        animateCounter('statHigh', statsCache.high, data.high_alerts);
        animateCounter('statActiveZones', statsCache.activeZones, data.active_zones);

        const topDisplay = data.top_species !== 'N/A'
            ? `${data.top_species.replace('_', ' ')}`
            : '—';
        document.getElementById('statTopSpecies').textContent = topDisplay;

        statsCache = {
            detectionsToday: data.detections_today,
            activeAlerts: data.critical_alerts + data.high_alerts,
            critical: data.critical_alerts,
            high: data.high_alerts,
            activeZones: data.active_zones,
            topSpecies: topDisplay,
        };
    } catch (e) {
        console.warn('Failed to fetch stats:', e);
    }
}

function animateCounter(elementId, from, to) {
    const el = document.getElementById(elementId);
    if (!el || from === to) {
        if (el) el.textContent = to;
        return;
    }

    const duration = 600;
    const startTime = performance.now();

    function tick(now) {
        const progress = Math.min((now - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
        const current = Math.round(from + (to - from) * eased);
        el.textContent = current;
        if (progress < 1) requestAnimationFrame(tick);
    }

    requestAnimationFrame(tick);
}

function updateStatsFromAlert(alert) {
    // Optimistic update on receiving an alert
    statsCache.detectionsToday++;
    document.getElementById('statDetectionsToday').textContent = statsCache.detectionsToday;

    if (alert.risk_level === 'CRITICAL') {
        statsCache.critical++;
        document.getElementById('statCritical').textContent = statsCache.critical;
    }
    if (alert.risk_level === 'CRITICAL' || alert.risk_level === 'HIGH') {
        statsCache.activeAlerts++;
        document.getElementById('statActiveAlerts').textContent = statsCache.activeAlerts;
    }
    if (alert.risk_level === 'HIGH') {
        statsCache.high++;
        document.getElementById('statHigh').textContent = statsCache.high;
    }
}

// ── Recent Detections Loader ─────────────────────

async function loadRecentDetections() {
    try {
        const res = await fetch('/api/detections/recent?n=20');
        const data = await res.json();
        if (data.length > 0) {
            const tbody = document.getElementById('detectionTableBody');
            tbody.innerHTML = '';
            data.forEach(det => {
                addDetectionRow({
                    timestamp: det.timestamp,
                    animal: det.animal_class,
                    animal_display: det.animal_class.replace('_', ' '),
                    confidence: det.confidence,
                    risk_level: getRiskLevel(det.animal_class),
                });
            });
        }
    } catch (e) {
        console.warn('Failed to load recent detections:', e);
    }
}

function getRiskLevel(animalClass) {
    const map = {
        elephant: 'CRITICAL', tiger_leopard: 'CRITICAL',
        gaur: 'HIGH', deer: 'HIGH', wild_boar: 'HIGH',
        sloth_bear: 'MEDIUM', monkey: 'MEDIUM', peacock: 'MEDIUM',
        reptile: 'LOW',
    };
    return map[animalClass] || 'LOW';
}

// ── System Status Poller ─────────────────────────

async function pollSystemStatus() {
    try {
        const res = await fetch('/api/system/status');
        const data = await res.json();

        // Update FPS badge
        const fpsBadge = document.getElementById('fpsBadge');
        if (fpsBadge && data.video) {
            fpsBadge.textContent = `${data.video.fps || 0} FPS`;
        }

        // Update live badge
        const liveBadge = document.getElementById('liveBadge');
        if (liveBadge) {
            liveBadge.textContent = data.video?.is_active ? '● LIVE' : '○ OFFLINE';
        }

    } catch (e) { /* silent */ }
}

// ── Initialize Dashboard ─────────────────────────

function initDashboard() {
    initSpeciesChart();
    fetchStats();
    updateSpeciesChart();
    loadRecentDetections();
    loadHistoricalAlerts();  // Load existing alerts from DB on page init

    // Periodic updates
    setInterval(fetchStats, 10000);          // Every 10s
    setInterval(updateSpeciesChart, 30000);  // Every 30s
    setInterval(pollSystemStatus, 5000);     // Every 5s
}
