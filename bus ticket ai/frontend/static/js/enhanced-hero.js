// Enhanced Hero Section JavaScript
document.addEventListener('DOMContentLoaded', function() {
    initializeHeroFeatures();
    initializeSearchForm();
    initializeAnimations();
    initializeModeToggle();
});

// Initialize Hero Features
function initializeHeroFeatures() {
    // Feature card interactions
    const featureCards = document.querySelectorAll('.feature-card.interactive');
    
    featureCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            const feature = this.dataset.feature;
            animateFeatureCard(this, feature);
        });
        
        card.addEventListener('click', function() {
            const feature = this.dataset.feature;
            handleFeatureClick(feature);
        });
    });
    
    // Animate progress bars on scroll
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const progressBars = entry.target.querySelectorAll('.progress-bar');
                progressBars.forEach(bar => {
                    bar.style.animation = 'progressAnimation 2s ease-out forwards';
                });
            }
        });
    });
    
    const featuresGrid = document.querySelector('.hero-features-grid');
    if (featuresGrid) {
        observer.observe(featuresGrid);
    }
}

// Animate Feature Card
function animateFeatureCard(card, feature) {
    const glow = card.querySelector('.feature-glow');
    if (glow) {
        glow.style.opacity = '1';
        setTimeout(() => {
            glow.style.opacity = '0';
        }, 300);
    }
}

// Handle Feature Click
function handleFeatureClick(feature) {
    switch(feature) {
        case 'pricing':
            showPricingModal();
            break;
        case 'safety':
            activateSafetyMode();
            break;
        case 'rewards':
            showRewardsInfo();
            break;
    }
}

// Initialize Search Form
function initializeSearchForm() {
    const searchForm = document.getElementById('searchForm');
    const fromInput = document.getElementById('from');
    const toInput = document.getElementById('to');
    const dateInput = document.getElementById('date');
    
    // Set minimum date to today
    if (dateInput) {
        const today = new Date().toISOString().split('T')[0];
        dateInput.min = today;
        dateInput.value = today;
    }
    
    // Form submission
    if (searchForm) {
        searchForm.addEventListener('submit', handleSearchSubmit);
    }
    
    // Input suggestions
    setupCitySuggestions(fromInput);
    setupCitySuggestions(toInput);
    
    // Input validation
    setupInputValidation();
}

// Handle Search Submit
async function handleSearchSubmit(e) {
    e.preventDefault();
    
    const searchBtn = e.target.querySelector('.search-btn.enhanced');
    const btnContent = searchBtn.querySelector('.btn-content');
    const btnLoading = searchBtn.querySelector('.btn-loading');
    const btnSuccess = searchBtn.querySelector('.btn-success');
    
    // Validate form
    if (!validateSearchForm()) {
        return;
    }
    
    // Show loading state
    btnContent.style.display = 'none';
    btnLoading.style.display = 'flex';
    searchBtn.disabled = true;
    
    // Simulate API call
    try {
        await simulateSearch();
        
        // Show success state
        btnLoading.style.display = 'none';
        btnSuccess.style.display = 'flex';
        
        // Redirect to search results after delay
        setTimeout(() => {
            redirectToSearchResults();
        }, 1500);
        
    } catch (error) {
        // Reset button on error
        btnLoading.style.display = 'none';
        btnContent.style.display = 'flex';
        searchBtn.disabled = false;
        showSearchError(error.message);
    }
}

// Validate Search Form
function validateSearchForm() {
    const from = document.getElementById('from').value.trim();
    const to = document.getElementById('to').value.trim();
    const date = document.getElementById('date').value;
    
    if (!from || !to || !date) {
        showSearchError('Please fill in all required fields');
        return false;
    }
    
    if (from.toLowerCase() === to.toLowerCase()) {
        showSearchError('Departure and destination cities must be different');
        return false;
    }
    
    return true;
}

// Simulate Search API Call
function simulateSearch() {
    return new Promise((resolve) => {
        setTimeout(resolve, 2000);
    });
}

// Redirect to Search Results
function redirectToSearchResults() {
    const formData = new FormData(document.getElementById('searchForm'));
    const params = new URLSearchParams();
    
    for (let [key, value] of formData.entries()) {
        params.append(key, value);
    }
    
    window.location.href = `search.html?${params.toString()}`;
}

// Show Search Error
function showSearchError(message) {
    // Create error toast
    const errorToast = document.createElement('div');
    errorToast.className = 'search-error-toast';
    errorToast.innerHTML = `
        <i class="fas fa-exclamation-circle"></i>
        <span>${message}</span>
    `;
    
    // Style the toast
    errorToast.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: #ef4444;
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 0.5rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        z-index: 1000;
        animation: slideInRight 0.3s ease;
    `;
    
    document.body.appendChild(errorToast);
    
    // Remove after 3 seconds
    setTimeout(() => {
        errorToast.style.animation = 'slideOutRight 0.3s ease';
        setTimeout(() => {
            document.body.removeChild(errorToast);
        }, 300);
    }, 3000);
}

// Setup City Suggestions
function setupCitySuggestions(input) {
    if (!input) return;
    
    const cities = [
        'Mumbai', 'Delhi', 'Bangalore', 'Chennai', 'Kolkata',
        'Hyderabad', 'Pune', 'Ahmedabad', 'Jaipur', 'Lucknow',
        'Surat', 'Kanpur', 'Nagpur', 'Indore', 'Thane'
    ];
    
    const suggestionsContainer = input.parentElement.querySelector('.input-suggestions');
    
    input.addEventListener('input', function() {
        const value = this.value.toLowerCase();
        if (value.length < 2) {
            suggestionsContainer.innerHTML = '';
            suggestionsContainer.style.display = 'none';
            return;
        }
        
        const matches = cities.filter(city => 
            city.toLowerCase().includes(value)
        );
        
        if (matches.length > 0) {
            suggestionsContainer.innerHTML = matches.map(city => `
                <div class="suggestion-item" data-city="${city}">
                    <i class="fas fa-map-marker-alt"></i>
                    ${city}
                </div>
            `).join('');
            
            suggestionsContainer.style.display = 'block';
            
            // Add click handlers
            suggestionsContainer.querySelectorAll('.suggestion-item').forEach(item => {
                item.addEventListener('click', function() {
                    input.value = this.dataset.city;
                    suggestionsContainer.innerHTML = '';
                    suggestionsContainer.style.display = 'none';
                });
            });
        } else {
            suggestionsContainer.innerHTML = '';
            suggestionsContainer.style.display = 'none';
        }
    });
    
    // Hide suggestions when clicking outside
    document.addEventListener('click', function(e) {
        if (!input.contains(e.target) && !suggestionsContainer.contains(e.target)) {
            suggestionsContainer.style.display = 'none';
        }
    });
}

// Setup Input Validation
function setupInputValidation() {
    const inputs = document.querySelectorAll('.search-form input[required]');
    
    inputs.forEach(input => {
        input.addEventListener('blur', function() {
            validateInput(this);
        });
        
        input.addEventListener('input', function() {
            if (this.classList.contains('error')) {
                validateInput(this);
            }
        });
    });
}

// Validate Individual Input
function validateInput(input) {
    const value = input.value.trim();
    
    if (!value && input.hasAttribute('required')) {
        input.classList.add('error');
        input.style.borderColor = '#ef4444';
        return false;
    }
    
    input.classList.remove('error');
    input.style.borderColor = '';
    return true;
}

// Initialize Animations
function initializeAnimations() {
    // Counter animation for stats
    const statNumbers = document.querySelectorAll('.stat-number');
    
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const target = parseInt(entry.target.dataset.target);
                animateCounter(entry.target, target);
                observer.unobserve(entry.target);
            }
        });
    });
    
    statNumbers.forEach(stat => {
        observer.observe(stat);
    });
    
    // Typing effect for title
    animateTitle();
    
    // Floating elements animation
    animateFloatingElements();
}

// Animate Counter
function animateCounter(element, target) {
    let current = 0;
    const increment = target / 100;
    const timer = setInterval(() => {
        current += increment;
        if (current >= target) {
            current = target;
            clearInterval(timer);
        }
        element.textContent = Math.floor(current).toLocaleString();
    }, 20);
}

// Animate Title
function animateTitle() {
    const titleLines = document.querySelectorAll('.title-line');
    const titleHighlight = document.querySelector('.title-highlight');
    
    titleLines.forEach((line, index) => {
        line.style.opacity = '0';
        line.style.transform = 'translateY(20px)';
        
        setTimeout(() => {
            line.style.transition = 'all 0.6s ease';
            line.style.opacity = '1';
            line.style.transform = 'translateY(0)';
        }, index * 200);
    });
    
    if (titleHighlight) {
        titleHighlight.style.opacity = '0';
        titleHighlight.style.transform = 'scale(0.8)';
        
        setTimeout(() => {
            titleHighlight.style.transition = 'all 0.8s ease';
            titleHighlight.style.opacity = '1';
            titleHighlight.style.transform = 'scale(1)';
        }, 400);
    }
}

// Animate Floating Elements
function animateFloatingElements() {
    const floatingElements = document.querySelectorAll('.floating-bus, .floating-price-tag, .floating-route');
    
    floatingElements.forEach((element, index) => {
        element.style.opacity = '0';
        element.style.transform = 'translateY(50px)';
        
        setTimeout(() => {
            element.style.transition = 'all 1s ease';
            element.style.opacity = '0.1';
            element.style.transform = 'translateY(0)';
        }, index * 200);
    });
}

// Initialize Mode Toggle
function initializeModeToggle() {
    const modeBtns = document.querySelectorAll('.mode-btn');
    
    modeBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const mode = this.dataset.mode;
            activateMode(mode);
        });
    });
}

// Activate Mode
function activateMode(mode) {
    const modeBtns = document.querySelectorAll('.mode-btn');
    const safetyAlert = document.getElementById('safetyAlert');
    
    // Update button states
    modeBtns.forEach(btn => {
        btn.classList.remove('active');
        if (btn.dataset.mode === mode) {
            btn.classList.add('active');
        }
    });
    
    // Handle mode-specific features
    switch(mode) {
        case 'safety':
            if (safetyAlert) {
                safetyAlert.style.display = 'flex';
                safetyAlert.style.animation = 'slideInDown 0.5s ease';
            }
            break;
        case 'premium':
            showPremiumFeatures();
            break;
        default:
            if (safetyAlert) {
                safetyAlert.style.display = 'none';
            }
    }
}

// Swap Locations
function swapLocations() {
    const fromInput = document.getElementById('from');
    const toInput = document.getElementById('to');
    
    const temp = fromInput.value;
    fromInput.value = toInput.value;
    toInput.value = temp;
    
    // Add animation
    fromInput.style.animation = 'swapAnimation 0.3s ease';
    toInput.style.animation = 'swapAnimation 0.3s ease';
    
    setTimeout(() => {
        fromInput.style.animation = '';
        toInput.style.animation = '';
    }, 300);
}

// Update Passengers
function updatePassengers(change) {
    const input = document.getElementById('passengers');
    const currentValue = parseInt(input.value);
    const newValue = currentValue + change;
    
    if (newValue >= 1 && newValue <= 10) {
        input.value = newValue;
        
        // Add animation
        input.style.animation = 'pulse 0.2s ease';
        setTimeout(() => {
            input.style.animation = '';
        }, 200);
    }
}

// Close Safety Alert
function closeSafetyAlert() {
    const safetyAlert = document.getElementById('safetyAlert');
    if (safetyAlert) {
        safetyAlert.style.animation = 'slideOutUp 0.3s ease';
        setTimeout(() => {
            safetyAlert.style.display = 'none';
        }, 300);
    }
}

// Scroll to Search
function scrollToSearch() {
    const searchCard = document.querySelector('.search-card');
    if (searchCard) {
        searchCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
        
        // Highlight the search form
        searchCard.style.animation = 'pulse 1s ease';
        setTimeout(() => {
            searchCard.style.animation = '';
        }, 1000);
    }
}

// Play Demo
function playDemo() {
    // Create demo modal
    const demoModal = document.createElement('div');
    demoModal.className = 'demo-modal';
    demoModal.innerHTML = `
        <div class="demo-modal-content">
            <div class="demo-modal-header">
                <h3>SmartBus Demo</h3>
                <button class="demo-modal-close" onclick="closeDemoModal()">
                    <i class="fas fa-times"></i>
                </button>
            </div>
            <div class="demo-modal-body">
                <div class="demo-video">
                    <div class="demo-placeholder">
                        <i class="fas fa-play-circle"></i>
                        <p>Interactive demo coming soon!</p>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Style the modal
    demoModal.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.8);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
        animation: fadeIn 0.3s ease;
    `;
    
    document.body.appendChild(demoModal);
}

// Close Demo Modal
function closeDemoModal() {
    const modal = document.querySelector('.demo-modal');
    if (modal) {
        modal.style.animation = 'fadeOut 0.3s ease';
        setTimeout(() => {
            document.body.removeChild(modal);
        }, 300);
    }
}

// Show Pricing Modal
function showPricingModal() {
    showToast('Dynamic pricing adjusts based on real-time demand and route popularity!', 'info');
}

// Activate Safety Mode
function activateSafetyMode() {
    const safetyBtn = document.querySelector('[data-mode="safety"]');
    if (safetyBtn) {
        safetyBtn.click();
    }
    showToast('Women\'s Safety Mode activated with enhanced security features!', 'success');
}

// Show Rewards Info
function showRewardsInfo() {
    showToast('Earn points on every booking and unlock exclusive benefits!', 'info');
}

// Show Premium Features
function showPremiumFeatures() {
    showToast('Premium mode offers priority boarding and exclusive lounges!', 'info');
}

// Show Toast Notification
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
        <i class="fas fa-${getToastIcon(type)}"></i>
        <span>${message}</span>
    `;
    
    // Style the toast
    toast.style.cssText = `
        position: fixed;
        bottom: 20px;
        right: 20px;
        background: ${getToastColor(type)};
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 0.5rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        z-index: 1000;
        animation: slideInUp 0.3s ease;
        max-width: 300px;
    `;
    
    document.body.appendChild(toast);
    
    // Remove after 3 seconds
    setTimeout(() => {
        toast.style.animation = 'slideOutDown 0.3s ease';
        setTimeout(() => {
            if (document.body.contains(toast)) {
                document.body.removeChild(toast);
            }
        }, 300);
    }, 3000);
}

// Get Toast Icon
function getToastIcon(type) {
    const icons = {
        'success': 'check-circle',
        'error': 'exclamation-circle',
        'info': 'info-circle',
        'warning': 'exclamation-triangle'
    };
    return icons[type] || 'info-circle';
}

// Get Toast Color
function getToastColor(type) {
    const colors = {
        'success': '#10b981',
        'error': '#ef4444',
        'info': '#3b82f6',
        'warning': '#f59e0b'
    };
    return colors[type] || '#3b82f6';
}

// Add CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideInRight {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    
    @keyframes slideOutRight {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
    
    @keyframes slideInDown {
        from { transform: translateY(-100%); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
    }
    
    @keyframes slideOutUp {
        from { transform: translateY(0); opacity: 1; }
        to { transform: translateY(-100%); opacity: 0; }
    }
    
    @keyframes slideInUp {
        from { transform: translateY(100%); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
    }
    
    @keyframes slideOutDown {
        from { transform: translateY(0); opacity: 1; }
        to { transform: translateY(100%); opacity: 0; }
    }
    
    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }
    
    @keyframes fadeOut {
        from { opacity: 1; }
        to { opacity: 0; }
    }
    
    @keyframes swapAnimation {
        0%, 100% { transform: translateX(0); }
        50% { transform: translateX(10px); }
    }
    
    @keyframes pulse {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.05); }
    }
    
    .suggestion-item {
        padding: 0.75rem 1rem;
        cursor: pointer;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        border-bottom: 1px solid #f3f4f6;
        transition: background 0.2s ease;
    }
    
    .suggestion-item:hover {
        background: #f9fafb;
    }
    
    .suggestion-item:last-child {
        border-bottom: none;
    }
    
    .demo-modal-content {
        background: white;
        border-radius: 1rem;
        max-width: 600px;
        width: 90%;
        max-height: 80vh;
        overflow: hidden;
    }
    
    .demo-modal-header {
        padding: 1.5rem;
        border-bottom: 1px solid #e5e7eb;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    
    .demo-modal-close {
        background: none;
        border: none;
        font-size: 1.5rem;
        cursor: pointer;
        color: #6b7280;
        padding: 0.5rem;
        border-radius: 0.5rem;
        transition: background 0.2s ease;
    }
    
    .demo-modal-close:hover {
        background: #f3f4f6;
    }
    
    .demo-modal-body {
        padding: 2rem;
    }
    
    .demo-placeholder {
        height: 300px;
        background: #f3f4f6;
        border-radius: 0.5rem;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        color: #6b7280;
    }
    
    .demo-placeholder i {
        font-size: 3rem;
        margin-bottom: 1rem;
    }
`;

document.head.appendChild(style);
