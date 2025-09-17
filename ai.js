// Check authentication on page load
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    setupFileInputs();
});

// Socket.io connection
const socket = io(window.location.origin);
const video = document.getElementById('video');
const statusDiv = document.getElementById('status');
const canvas = document.createElement('canvas');
let isStreaming = false;

// UI Elements
const startCameraBtn = document.getElementById('startCamera');
const cameraBtn = document.getElementById('cameraBtn');
const videoBtn = document.getElementById('videoBtn');
const cameraSection = document.getElementById('cameraSection');
const videoSection = document.getElementById('videoSection');
const videoUploadForm = document.getElementById('videoUploadForm');

// File input elements
const fileInputs = document.querySelectorAll('input[type="file"]');

// Socket event handlers
socket.on('connect', () => {
    console.log('Connected to server');
    statusDiv.textContent = 'Connected to server. Ready for vehicle detection.';
});

socket.on('metrics_update', (data) => {
    updateVisualization(data);
    statusDiv.textContent = `Detecting vehicles: Count=${data.vehicleCount}, Wait Time=${data.waitTime.toFixed(1)}s`;
});

socket.on('processing_complete', (data) => {
    statusDiv.textContent = 'Video processing completed.';
});

socket.on('processing_error', (data) => {
    statusDiv.textContent = `Error: ${data.message}`;
});

// Input selection handlers
cameraBtn.onclick = () => {
    stopVideoProcessing(); // Stop any ongoing processing
    cameraSection.classList.remove('hidden');
    videoSection.classList.add('hidden');
    videoBtn.classList.remove('bg-green-600');
    cameraBtn.classList.add('bg-blue-600');
    statusDiv.textContent = 'Camera mode selected. Click "Start Camera" to begin.';
};

videoBtn.onclick = () => {
    stopVideoProcessing(); // Stop any ongoing processing
    videoSection.classList.remove('hidden');
    cameraSection.classList.add('hidden');
    cameraBtn.classList.remove('bg-blue-600');
    videoBtn.classList.add('bg-green-600');
    statusDiv.textContent = 'Video mode selected. Upload videos for processing.';
};

// Camera handling
startCameraBtn.onclick = async function() {
    if (isStreaming) {
        stopVideoProcessing();
        return;
    }

    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    frameRate: { ideal: 15 }
                }
            });
            
            video.srcObject = stream;
            startCameraBtn.textContent = 'Stop Camera';
            startCameraBtn.classList.remove('bg-blue-500', 'hover:bg-blue-600');
            startCameraBtn.classList.add('bg-red-500', 'hover:bg-red-600');
            statusDiv.textContent = 'Camera activated. Detecting vehicles...';
            isStreaming = true;
            startVideoProcessing();
        } catch (err) {
            statusDiv.textContent = 'Error accessing camera: ' + err.message;
        }
    } else {
        statusDiv.textContent = 'Camera not supported on this device.';
    }
};

function startVideoProcessing() {
    if (!isStreaming) return;
    
    video.addEventListener('loadeddata', () => {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext('2d');
        
        const processFrame = () => {
            if (!isStreaming) return;
            
            ctx.drawImage(video, 0, 0);
            const frame = canvas.toDataURL('image/jpeg', 0.7);
            
            if (frame.length > 0) {
                socket.emit('video_frame', { frame });
            }
        };
        
        window.streamInterval = setInterval(processFrame, 1000/15); // 15 FPS
    });
}

function stopVideoProcessing() {
    if (isStreaming) {
        isStreaming = false;
        clearInterval(window.streamInterval);
        
        if (video.srcObject) {
            const tracks = video.srcObject.getTracks();
            tracks.forEach(track => track.stop());
            video.srcObject = null;
        }
        
        startCameraBtn.textContent = 'Start Camera';
        startCameraBtn.classList.remove('bg-red-500', 'hover:bg-red-600');
        startCameraBtn.classList.add('bg-blue-500', 'hover:bg-blue-600');
        statusDiv.textContent = 'Camera stopped.';
    }
}

// File input setup
function setupFileInputs() {
    fileInputs.forEach(input => {
        input.addEventListener('change', function(e) {
            const file = e.target.files[0];
            const parent = e.target.parentElement;
            const label = parent.querySelector('p');
            
            if (file) {
                label.textContent = file.name;
                parent.classList.add('border-green-500');
                parent.classList.remove('border-dashed');
            } else {
                label.textContent = 'Upload video';
                parent.classList.remove('border-green-500');
                parent.classList.add('border-dashed');
            }
        });
    });
}

// Video file handling
videoUploadForm.onsubmit = async function(e) {
    e.preventDefault();
    
    const formData = new FormData();
    let videoCount = 0;
    
    ['north', 'south', 'east', 'west'].forEach(direction => {
        const file = this.elements[direction].files[0];
        if (file) {
            formData.append(direction, file);
            videoCount++;
        }
    });
    
    if (videoCount === 0) {
        statusDiv.textContent = 'Please select at least one video file.';
        return;
    }
    
    try {
        statusDiv.textContent = 'Uploading videos...';
        
        const response = await fetch('/upload/video', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        if (response.ok) {
            statusDiv.textContent = 'Videos uploaded. Processing...';
            socket.emit('start_video_processing', { files: data.files });  // Use data.files instead of data.filenames
        } else {
            statusDiv.textContent = data.error || 'Error uploading videos';
        }
    } catch (error) {
        statusDiv.textContent = 'Error: ' + error.message;
    }
};

// Store historical data for time series
let timeSeriesData = [];
const maxDataPoints = 50;  // Maximum number of points to show in time series

// D3.js visualization
function updateVisualization(data) {
    // Update time series data
    const timestamp = new Date();
    timeSeriesData.push({
        time: timestamp,
        vehicleCount: data.vehicleCount || 0,
        waitTime: data.waitTime || 0,
        directionCounts: data.directionCounts || {}
    });

    // Keep only the last maxDataPoints
    if (timeSeriesData.length > maxDataPoints) {
        timeSeriesData = timeSeriesData.slice(-maxDataPoints);
    }

    // Update metrics summary
    updateMetricsSummary(data);

    // Clear previous visualizations
    d3.select('#visualization').html('');

    // Create a container with responsive grid layout
    const container = d3.select('#visualization')
        .append('div')
        .attr('class', 'grid grid-cols-1 md:grid-cols-2 gap-6 p-4');

// Function to update metrics summary cards
function updateMetricsSummary(data) {
    // Update total vehicles
    document.getElementById('totalVehicles').textContent = data.vehicleCount || 0;

    // Update average wait time
    document.getElementById('avgWaitTime').textContent = 
        `${(data.waitTime || 0).toFixed(1)}s`;

    // Calculate and update traffic density
    const maxVehicles = 50;  // Maximum expected vehicles
    const density = Math.min(100, ((data.vehicleCount || 0) / maxVehicles) * 100);
    document.getElementById('trafficDensity').textContent = 
        `${Math.round(density)}%`;

    // Update processing status
    const processingStatus = document.getElementById('processingStatus');
    if (isStreaming) {
        processingStatus.textContent = 'Active';
        processingStatus.classList.remove('text-gray-600');
        processingStatus.classList.add('text-green-600');
    } else {
        processingStatus.textContent = 'Idle';
        processingStatus.classList.remove('text-green-600');
        processingStatus.classList.add('text-gray-600');
    }
}

    // 1. Direction-wise Vehicle Count Bar Chart
    createDirectionBarChart(container, data);

    // 2. Time Series Chart
    createTimeSeriesChart(container);

    // 3. Traffic Density Gauge
    createTrafficGauge(container, data);

    // 4. Wait Time Distribution
    createWaitTimeChart(container, data);
}

function createDirectionBarChart(container, data) {
    const margin = { top: 20, right: 20, bottom: 30, left: 40 };
    const width = 400 - margin.left - margin.right;
    const height = 250 - margin.top - margin.bottom;

    const directionDiv = container.append('div')
        .attr('class', 'bg-white p-4 rounded-lg shadow');

    directionDiv.append('h3')
        .attr('class', 'text-lg font-semibold mb-2')
        .text('Vehicles by Direction');

    const svg = directionDiv.append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom)
        .append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    const directions = ['north', 'south', 'east', 'west'];
    const counts = directions.map(dir => ({
        direction: dir,
        count: (data.directionCounts && data.directionCounts[dir]) || 0
    }));

    const x = d3.scaleBand()
        .range([0, width])
        .padding(0.1)
        .domain(directions);

    const y = d3.scaleLinear()
        .range([height, 0])
        .domain([0, d3.max(counts, d => d.count) || 10]);

    // Add bars
    svg.selectAll('.bar')
        .data(counts)
        .enter().append('rect')
        .attr('class', 'bar')
        .attr('x', d => x(d.direction))
        .attr('width', x.bandwidth())
        .attr('y', d => y(d.count))
        .attr('height', d => height - y(d.count))
        .attr('fill', d => {
            const colors = {
                north: '#4299E1',
                south: '#48BB78',
                east: '#ED8936',
                west: '#9F7AEA'
            };
            return colors[d.direction];
        });

    // Add labels
    svg.append('g')
        .attr('transform', `translate(0,${height})`)
        .call(d3.axisBottom(x));

    svg.append('g')
        .call(d3.axisLeft(y));
}

function createTimeSeriesChart(container) {
    const margin = { top: 20, right: 20, bottom: 30, left: 40 };
    const width = 400 - margin.left - margin.right;
    const height = 250 - margin.top - margin.bottom;

    const timeSeriesDiv = container.append('div')
        .attr('class', 'bg-white p-4 rounded-lg shadow');

    timeSeriesDiv.append('h3')
        .attr('class', 'text-lg font-semibold mb-2')
        .text('Traffic Flow Over Time');

    const svg = timeSeriesDiv.append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom)
        .append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    const x = d3.scaleTime()
        .range([0, width])
        .domain(d3.extent(timeSeriesData, d => d.time));

    const y = d3.scaleLinear()
        .range([height, 0])
        .domain([0, d3.max(timeSeriesData, d => d.vehicleCount) || 10]);

    // Add line
    const line = d3.line()
        .x(d => x(d.time))
        .y(d => y(d.vehicleCount))
        .curve(d3.curveMonotoneX);

    svg.append('path')
        .datum(timeSeriesData)
        .attr('class', 'line')
        .attr('fill', 'none')
        .attr('stroke', '#4299E1')
        .attr('stroke-width', 2)
        .attr('d', line);

    // Add axes
    svg.append('g')
        .attr('transform', `translate(0,${height})`)
        .call(d3.axisBottom(x).ticks(5));

    svg.append('g')
        .call(d3.axisLeft(y));
}

function createTrafficGauge(container, data) {
    const margin = { top: 20, right: 20, bottom: 30, left: 40 };
    const width = 400 - margin.left - margin.right;
    const height = 250 - margin.top - margin.bottom;

    const gaugeDiv = container.append('div')
        .attr('class', 'bg-white p-4 rounded-lg shadow');

    gaugeDiv.append('h3')
        .attr('class', 'text-lg font-semibold mb-2')
        .text('Traffic Density');

    const svg = gaugeDiv.append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom)
        .append('g')
        .attr('transform', `translate(${(width + margin.left + margin.right) / 2},${(height + margin.top + margin.bottom) / 2})`);

    const radius = Math.min(width, height) / 2;
    const arc = d3.arc()
        .innerRadius(radius * 0.6)
        .outerRadius(radius);

    // Calculate traffic density percentage
    const maxVehicles = 50;  // Adjust based on your requirements
    const density = Math.min(100, (data.vehicleCount / maxVehicles) * 100);

    // Create gradient color based on density
    const color = d3.scaleLinear()
        .domain([0, 50, 100])
        .range(['#48BB78', '#ED8936', '#F56565']);

    // Create gauge segments
    const pie = d3.pie()
        .startAngle(-Math.PI / 2)
        .endAngle(Math.PI / 2)
        .value(d => d);

    const segments = pie([density, 100 - density]);

    svg.selectAll('path')
        .data(segments)
        .enter()
        .append('path')
        .attr('d', arc)
        .attr('fill', (d, i) => i === 0 ? color(density) : '#E2E8F0');

    // Add density text
    svg.append('text')
        .attr('class', 'text-2xl font-bold')
        .attr('text-anchor', 'middle')
        .attr('dy', '0.3em')
        .text(`${Math.round(density)}%`);
}

function createWaitTimeChart(container, data) {
    const margin = { top: 20, right: 20, bottom: 30, left: 40 };
    const width = 400 - margin.left - margin.right;
    const height = 250 - margin.top - margin.bottom;

    const waitTimeDiv = container.append('div')
        .attr('class', 'bg-white p-4 rounded-lg shadow');

    waitTimeDiv.append('h3')
        .attr('class', 'text-lg font-semibold mb-2')
        .text('Average Wait Time');

    const svg = waitTimeDiv.append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom)
        .append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    // Create gradient
    const gradient = svg.append('defs')
        .append('linearGradient')
        .attr('id', 'wait-time-gradient')
        .attr('x1', '0%')
        .attr('y1', '0%')
        .attr('x2', '0%')
        .attr('y2', '100%');

    gradient.append('stop')
        .attr('offset', '0%')
        .attr('stop-color', '#F56565');

    gradient.append('stop')
        .attr('offset', '100%')
        .attr('stop-color', '#48BB78');

    // Add wait time bar
    const maxWaitTime = 30;  // Maximum expected wait time in seconds
    const waitTimeHeight = (data.waitTime / maxWaitTime) * height;

    svg.append('rect')
        .attr('x', width / 4)
        .attr('y', height - waitTimeHeight)
        .attr('width', width / 2)
        .attr('height', waitTimeHeight)
        .attr('fill', 'url(#wait-time-gradient)');

    // Add scale
    const y = d3.scaleLinear()
        .range([height, 0])
        .domain([0, maxWaitTime]);

    svg.append('g')
        .call(d3.axisLeft(y));

    // Add wait time text
    svg.append('text')
        .attr('x', width / 2)
        .attr('y', height - waitTimeHeight - 10)
        .attr('text-anchor', 'middle')
        .text(`${Math.round(data.waitTime)}s`);
}
