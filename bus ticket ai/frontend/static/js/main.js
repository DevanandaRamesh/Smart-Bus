// Main JavaScript functionality
class MainApp {
    constructor() {
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.initializeAnimations();
        this.loadInitialData();
    }

    setupEventListeners() {
        // Smooth scrolling for anchor links
        document.querySelectorAll('a[href^="#"]').forEach(anchor => {
            anchor.addEventListener('click', (e) => {
                e.preventDefault();
                const target = document.querySelector(anchor.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                }
            });
        });

        // Form validation
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
            form.addEventListener('submit', (e) => {
                if (!form.checkValidity()) {
                    e.preventDefault();
                    e.stopPropagation();
                }
                form.classList.add('was-validated');
            });
        });

        // Auto-hide alerts after 5 seconds
        document.addEventListener('DOMContentLoaded', () => {
            const alerts = document.querySelectorAll('.alert');
            alerts.forEach(alert => {
                setTimeout(() => {
                    if (alert.parentNode) {
                        alert.remove();
                    }
                }, 5000);
            });
        });
    }

    initializeAnimations() {
        // Counter animation for stats
        const counters = document.querySelectorAll('[data-counter]');
        const speed = 200;

        const animateCounter = (counter) => {
            const target = +counter.getAttribute('data-counter');
            const increment = target / speed;
            
            const updateCounter = () => {
                const current = +counter.innerText;
                
                if (current < target) {
                    counter.innerText = Math.ceil(current + increment);
                    setTimeout(updateCounter, 1);
                } else {
                    counter.innerText = target.toLocaleString();
                }
            };

            updateCounter();
        };

        // Intersection Observer for counter animation
        const observerOptions = {
            threshold: 0.5,
            rootMargin: '0px 0px -100px 0px'
        };

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    animateCounter(entry.target);
                    observer.unobserve(entry.target);
                }
            });
        }, observerOptions);

        counters.forEach(counter => {
            observer.observe(counter);
        });

        // Fade in animation for elements
        const fadeElements = document.querySelectorAll('.feature-card, .step-card, .dashboard-card');
        
        const fadeObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('fade-in');
                    fadeObserver.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.1
        });

        fadeElements.forEach(element => {
            fadeObserver.observe(element);
        });
    }

    async loadInitialData() {
        try {
            // Load routes and agencies for autocomplete
            await this.loadRoutes();
            await this.loadAgencies();
            
            // Update user info if logged in
            if (authManager.isAuthenticated()) {
                authManager.updateUI();
            }
        } catch (error) {
            console.error('Error loading initial data:', error);
        }
    }

    async loadRoutes() {
        try {
            const routes = await api.getRoutes();
            // Store routes for autocomplete use
            this.availableRoutes = routes.routes || [];
        } catch (error) {
            console.error('Error loading routes:', error);
        }
    }

    async loadAgencies() {
        try {
            const agencies = await api.getAgencies();
            // Store agencies for display
            this.availableAgencies = agencies.agencies || [];
        } catch (error) {
            console.error('Error loading agencies:', error);
        }
    }

    // Utility method to show loading state
    showLoadingState(elementId, message = 'Loading...') {
        const element = document.getElementById(elementId);
        if (element) {
            element.innerHTML = `
                <div class="text-center py-5">
                    <div class="spinner-border text-primary mb-3" role="status">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    <p class="text-muted">${message}</p>
                </div>
            `;
        }
    }

    // Utility method to show error state
    showErrorState(elementId, message = 'Something went wrong', actionText = 'Retry', actionCallback) {
        const element = document.getElementById(elementId);
        if (element) {
            element.innerHTML = `
                <div class="text-center py-5">
                    <i class="fas fa-exclamation-triangle fa-3x text-warning mb-3"></i>
                    <h5>${message}</h5>
                    <p class="text-muted">Please try again or contact support if the problem persists.</p>
                    ${actionCallback ? `
                        <button class="btn btn-primary" onclick="${actionCallback}">
                            <i class="fas fa-redo me-2"></i>${actionText}
                        </button>
                    ` : ''}
                </div>
            `;
        }
    }

    // Utility method to show empty state
    showEmptyState(elementId, message = 'No data available', icon = 'fas fa-inbox') {
        const element = document.getElementById(elementId);
        if (element) {
            element.innerHTML = `
                <div class="text-center py-5">
                    <i class="${icon} fa-3x text-muted mb-3"></i>
                    <h5>${message}</h5>
                </div>
            `;
        }
    }

    // Format relative time (e.g., "2 hours ago")
    formatRelativeTime(dateString) {
        const date = new Date(dateString);
        const now = new Date();
        const diffMs = now - date;
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMins / 60);
        const diffDays = Math.floor(diffHours / 24);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins} minute${diffMins > 1 ? 's' : ''} ago`;
        if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
        if (diffDays < 7) return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
        
        return formatDate(dateString);
    }

    // Get user-friendly status text
    getStatusText(status) {
        const statusMap = {
            'pending': 'Pending',
            'confirmed': 'Confirmed',
            'cancelled': 'Cancelled',
            'completed': 'Completed',
            'paid': 'Paid',
            'failed': 'Failed',
            'refunded': 'Refunded'
        };
        return statusMap[status] || status;
    }

    // Get status badge class
    getStatusBadgeClass(status) {
        const classMap = {
            'pending': 'warning',
            'confirmed': 'success',
            'cancelled': 'danger',
            'completed': 'info',
            'paid': 'success',
            'failed': 'danger',
            'refunded': 'secondary'
        };
        return classMap[status] || 'secondary';
    }

    // Copy text to clipboard
    async copyToClipboard(text) {
        try {
            await navigator.clipboard.writeText(text);
            showAlert('Copied to clipboard!', 'success');
        } catch (error) {
            // Fallback for older browsers
            const textArea = document.createElement('textarea');
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            showAlert('Copied to clipboard!', 'success');
        }
    }

    // Download content as file
    downloadFile(content, filename, mimeType = 'text/plain') {
        const blob = new Blob([content], { type: mimeType });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
    }

    // Print content
    printContent(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            const printWindow = window.open('', '_blank');
            printWindow.document.write(`
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Print</title>
                    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
                    <style>
                        body { padding: 20px; }
                        .no-print { display: none; }
                        @media print {
                            .no-print { display: none !important; }
                        }
                    </style>
                </head>
                <body>
                    ${element.innerHTML}
                </body>
                </html>
            `);
            printWindow.document.close();
            printWindow.print();
        }
    }

    // Share content (Web Share API)
    async shareContent(title, text, url) {
        if (navigator.share) {
            try {
                await navigator.share({
                    title: title,
                    text: text,
                    url: url
                });
            } catch (error) {
                console.log('Share cancelled or failed:', error);
            }
        } else {
            // Fallback: copy to clipboard
            this.copyToClipboard(`${title}: ${text} ${url}`);
        }
    }

    // Debounce function for search inputs
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    // Throttle function for scroll events
    throttle(func, limit) {
        let inThrottle;
        return function() {
            const args = arguments;
            const context = this;
            if (!inThrottle) {
                func.apply(context, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    }

    // Check if element is in viewport
    isElementInViewport(element) {
        const rect = element.getBoundingClientRect();
        return (
            rect.top >= 0 &&
            rect.left >= 0 &&
            rect.bottom <= (window.innerHeight || document.documentElement.clientHeight) &&
            rect.right <= (window.innerWidth || document.documentElement.clientWidth)
        );
    }

    // Scroll to top functionality
    scrollToTop() {
        window.scrollTo({
            top: 0,
            behavior: 'smooth'
        });
    }

    // Initialize scroll to top button
    initScrollToTop() {
        const scrollButton = document.createElement('button');
        scrollButton.innerHTML = '<i class="fas fa-arrow-up"></i>';
        scrollButton.className = 'btn btn-primary scroll-to-top';
        scrollButton.style.cssText = `
            position: fixed;
            bottom: 20px;
            right: 20px;
            width: 50px;
            height: 50px;
            border-radius: 50%;
            display: none;
            z-index: 1000;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        `;
        
        document.body.appendChild(scrollButton);
        
        // Show/hide button based on scroll position
        window.addEventListener('scroll', () => {
            if (window.pageYOffset > 300) {
                scrollButton.style.display = 'block';
            } else {
                scrollButton.style.display = 'none';
            }
        });
        
        // Scroll to top on click
        scrollButton.addEventListener('click', () => {
            this.scrollToTop();
        });
    }
}

// Initialize main app
const mainApp = new MainApp();

// Make main app globally available
window.mainApp = mainApp;

// Initialize scroll to top button
document.addEventListener('DOMContentLoaded', () => {
    mainApp.initScrollToTop();
});

// Global utility functions
window.scrollToTop = () => mainApp.scrollToTop();
window.formatRelativeTime = (date) => mainApp.formatRelativeTime(date);
window.getStatusText = (status) => mainApp.getStatusText(status);
window.getStatusBadgeClass = (status) => mainApp.getStatusBadgeClass(status);
window.copyToClipboard = (text) => mainApp.copyToClipboard(text);
window.downloadFile = (content, filename, mimeType) => mainApp.downloadFile(content, filename, mimeType);
window.printContent = (elementId) => mainApp.printContent(elementId);
window.shareContent = (title, text, url) => mainApp.shareContent(title, text, url);
window.debounce = (func, wait) => mainApp.debounce(func, wait);
window.throttle = (func, limit) => mainApp.throttle(func, limit);
