// WebSocket connection setup
const socket = io(window.location.origin);

// Traffic light state management
let currentLight = 'red';

// Socket event listeners
socket.on('connect', () => {
    console.log('Connected to server');
});

socket.on('light_changed', (data) => {
    setLightUI(data.light);
});

socket.on('metrics_update', (data) => {
    updateMetrics(data);
});

// Update traffic metrics display
function updateMetrics(data) {
    document.getElementById('vehicleCount').textContent = data.vehicle_count || 0;
    document.getElementById('waitTime').textContent = data.average_wait_time || 0;
}

// Set traffic light state
function setLight(color) {
    socket.emit('change_light', { light: color });
    setLightUI(color);
    currentLight = color;
}

// Update traffic light UI
function setLightUI(color) {
    ['red', 'yellow', 'green'].forEach(c => {
        document.getElementById(c).style.opacity = (c === color) ? '1' : '0.5';
    });
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    setLight('red');
});

// Periodically check authentication
setInterval(checkAuth, 60000); // Check every minute
