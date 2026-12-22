/**
 * V2X WebSocket Client — auto-reconnecting WebSocket handler.
 */
class V2XWebSocket {
    constructor() {
        this.ws = null;
        this.url = `ws://${window.location.host}/api/alerts/ws`;
        this.isConnected = false;
        this.reconnectDelay = 2000;
        this.maxReconnectDelay = 30000;
        this.currentDelay = this.reconnectDelay;
        this.handlers = {};
        this.messageQueue = [];
    }

    /**
     * Register an event handler.
     * @param {string} eventType - e.g., 'V2X_ANIMAL_ALERT', 'CONNECTED', 'HEARTBEAT'
     * @param {Function} callback
     */
    on(eventType, callback) {
        if (!this.handlers[eventType]) {
            this.handlers[eventType] = [];
        }
        this.handlers[eventType].push(callback);
    }

    /**
     * Emit to registered handlers.
     */
    _emit(eventType, data) {
        const callbacks = this.handlers[eventType] || [];
        callbacks.forEach(cb => {
            try { cb(data); }
            catch (e) { console.error(`WS handler error [${eventType}]:`, e); }
        });
        // Also emit to wildcard handlers
        (this.handlers['*'] || []).forEach(cb => {
            try { cb(eventType, data); }
            catch (e) { console.error('WS wildcard handler error:', e); }
        });
    }

    /**
     * Connect to the WebSocket server.
     */
    connect() {
        if (this.ws && (this.ws.readyState === WebSocket.CONNECTING || this.ws.readyState === WebSocket.OPEN)) {
            return;
        }

        console.log('[WS] Connecting to', this.url);
        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => {
            console.log('[WS] Connected');
            this.isConnected = true;
            this.currentDelay = this.reconnectDelay;
            this._emit('_connected', {});
            this._updateUI(true);

            // Send queued messages
            while (this.messageQueue.length > 0) {
                this.ws.send(this.messageQueue.shift());
            }
        };

        this.ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                const eventType = data.type || 'UNKNOWN';
                this._emit(eventType, data);
            } catch (e) {
                console.warn('[WS] Non-JSON message:', event.data);
            }
        };

        this.ws.onclose = (event) => {
            console.log('[WS] Disconnected. Code:', event.code);
            this.isConnected = false;
            this._updateUI(false);
            this._emit('_disconnected', { code: event.code });
            this._scheduleReconnect();
        };

        this.ws.onerror = (error) => {
            console.error('[WS] Error:', error);
            this._emit('_error', { error });
        };
    }

    /**
     * Send a message (queued if not connected).
     */
    send(message) {
        const payload = typeof message === 'string' ? message : JSON.stringify(message);
        if (this.isConnected && this.ws) {
            this.ws.send(payload);
        } else {
            this.messageQueue.push(payload);
        }
    }

    /**
     * Schedule reconnection with exponential backoff.
     */
    _scheduleReconnect() {
        console.log(`[WS] Reconnecting in ${this.currentDelay}ms...`);
        setTimeout(() => {
            this.connect();
        }, this.currentDelay);
        this.currentDelay = Math.min(this.currentDelay * 1.5, this.maxReconnectDelay);
    }

    /**
     * Update connection status UI.
     */
    _updateUI(connected) {
        const dot = document.getElementById('statusDot');
        const text = document.getElementById('statusText');
        if (dot && text) {
            if (connected) {
                dot.classList.add('connected');
                text.textContent = 'Connected';
            } else {
                dot.classList.remove('connected');
                text.textContent = 'Disconnected';
            }
        }
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
        this.isConnected = false;
    }
}

// Global instance
const v2xSocket = new V2XWebSocket();
