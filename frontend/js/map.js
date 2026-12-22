/**
 * V2X Map — Leaflet.js map showing RSU monitoring zones on Western Ghats.
 */

let zoneMap = null;
let zoneMarkers = [];

const RISK_COLORS = {
    CRITICAL: '#ff1744',
    HIGH: '#ff9100',
    MEDIUM: '#ffd600',
    LOW: '#69f0ae',
};

// Custom dark tile layer (no API key needed)
const DARK_TILES = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png';
const TILE_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>';

function initMap() {
    const container = document.getElementById('zone-map');
    if (!container) return;

    // Center on Western Ghats, India
    zoneMap = L.map('zone-map', {
        center: [11.5, 76.5],
        zoom: 7,
        zoomControl: false,
        attributionControl: false,
    });

    // Dark theme tiles
    L.tileLayer(DARK_TILES, {
        attribution: TILE_ATTRIBUTION,
        maxZoom: 18,
        subdomains: 'abcd',
    }).addTo(zoneMap);

    // Add zoom control to top-right
    L.control.zoom({ position: 'topright' }).addTo(zoneMap);

    // Load zones
    loadZones();
}

async function loadZones() {
    try {
        const res = await fetch('/api/zones');
        const zones = await res.json();

        // Clear existing markers
        zoneMarkers.forEach(m => zoneMap.removeLayer(m));
        zoneMarkers = [];

        zones.forEach(zone => {
            if (!zone.latitude || !zone.longitude) return;

            // Create pulsing marker
            const markerIcon = L.divIcon({
                className: 'zone-marker',
                html: `
                    <div style="
                        width: 16px; height: 16px;
                        background: ${zone.is_active ? '#00d4ff' : '#64748b'};
                        border-radius: 50%;
                        border: 2px solid rgba(255,255,255,0.3);
                        box-shadow: 0 0 12px ${zone.is_active ? 'rgba(0,212,255,0.5)' : 'transparent'};
                        position: relative;
                    ">
                        ${zone.is_active ? `
                        <div style="
                            position: absolute;
                            top: -4px; left: -4px;
                            width: 24px; height: 24px;
                            border-radius: 50%;
                            border: 2px solid rgba(0,212,255,0.4);
                            animation: mapPulse 2s ease-out infinite;
                        "></div>` : ''}
                    </div>
                `,
                iconSize: [16, 16],
                iconAnchor: [8, 8],
            });

            const marker = L.marker([zone.latitude, zone.longitude], { icon: markerIcon })
                .addTo(zoneMap);

            // Popup
            marker.bindPopup(`
                <div style="font-family:Inter,sans-serif; min-width:200px;">
                    <h3 style="margin:0 0 6px; font-size:0.9rem; color:#1a1a2e;">
                        📍 ${zone.name}
                    </h3>
                    <p style="margin:0 0 8px; font-size:0.78rem; color:#555;">
                        ${zone.description}
                    </p>
                    <div style="display:flex; gap:8px; font-size:0.72rem;">
                        <span style="
                            padding:2px 8px; border-radius:4px;
                            background:${zone.is_active ? '#e8f5e9' : '#fbe9e7'};
                            color:${zone.is_active ? '#2e7d32' : '#c62828'};
                            font-weight:600;
                        ">${zone.is_active ? 'ACTIVE' : 'OFFLINE'}</span>
                        <span style="color:#999;">
                            ${zone.latitude.toFixed(4)}, ${zone.longitude.toFixed(4)}
                        </span>
                    </div>
                </div>
            `, { closeButton: false, maxWidth: 280 });

            zoneMarkers.push(marker);
        });

        // Fit bounds to show all markers
        if (zoneMarkers.length > 0) {
            const group = L.featureGroup(zoneMarkers);
            zoneMap.fitBounds(group.getBounds().pad(0.3));
        }

    } catch (e) {
        console.warn('Failed to load zones:', e);
    }
}

// Add CSS for map marker animation
const mapStyle = document.createElement('style');
mapStyle.textContent = `
    @keyframes mapPulse {
        0% { transform: scale(1); opacity: 0.8; }
        100% { transform: scale(2.5); opacity: 0; }
    }
    .zone-marker { background: transparent !important; border: none !important; }
    .leaflet-popup-content-wrapper {
        background: rgba(255,255,255,0.95);
        backdrop-filter: blur(8px);
        border-radius: 10px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    }
    .leaflet-popup-tip { background: rgba(255,255,255,0.95); }
`;
document.head.appendChild(mapStyle);
