// SmartBus Landing Page JavaScript

// Women's Safety Toggle Function
window.toggleWomenSafety = function () {
    const toggleBtn = document.querySelector('.women-safety-toggle');
    const searchForm = document.getElementById('searchForm');

    if (toggleBtn && searchForm) {
        // Toggle active state
        toggleBtn.classList.toggle('active');

        // Show notification
        if (toggleBtn.classList.contains('active')) {
            showNotification('Women\'s Safety Mode activated. Your safety is our priority!', 'success');

            // Add women-only filter to search
            const fromSelect = document.getElementById('from');
            const toSelect = document.getElementById('to');
            const dateInput = document.getElementById('date');

            if (fromSelect && toSelect && dateInput) {
                // Store women's safety preference
                localStorage.setItem('womensSafetyMode', 'true');

                // Add visual indicator to search form
                searchForm.classList.add('womens-safety-active');

                // Optionally pre-fill with women-friendly routes
                const safeRoutes = [
                    { from: 'mumbai', to: 'pune' },
                    { from: 'bangalore', to: 'chennai' },
                    { from: 'delhi', to: 'jaipur' }
                ];

                // Set a safe default route if available
                const currentFrom = fromSelect.value.toLowerCase();
                const safeRoute = safeRoutes.find(route =>
                    route.from === currentFrom || route.to === currentFrom
                );

                if (safeRoute) {
                    fromSelect.value = safeRoute.from;
                    toSelect.value = safeRoute.to;
                }
            }
        } else {
            showNotification('Women\'s Safety Mode deactivated', 'info');
            localStorage.removeItem('womensSafetyMode');
            searchForm.classList.remove('womens-safety-active');
        }
    }
};

// Initialize Women's Safety Mode on page load
document.addEventListener('DOMContentLoaded', function () {
    const womensSafetyMode = localStorage.getItem('womensSafetyMode');
    const toggleBtn = document.querySelector('.women-safety-toggle');
    const searchForm = document.getElementById('searchForm');

    if (womensSafetyMode === 'true' && toggleBtn && searchForm) {
        toggleBtn.classList.add('active');
        searchForm.classList.add('womens-safety-active');
    }
});

// Navigation functionality
document.addEventListener('DOMContentLoaded', function () {
    const navbar = document.getElementById('navbar');
    const navToggle = document.getElementById('navToggle');
    const navMenu = document.getElementById('navMenu');
    const navLinks = document.querySelectorAll('.nav-link');

    // Navbar scroll effect
    window.addEventListener('scroll', function () {
        if (window.scrollY > 50) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
    });

    // Mobile menu toggle
    navToggle.addEventListener('click', function () {
        navMenu.classList.toggle('active');
        navToggle.classList.toggle('active');
    });

    // Close mobile menu when clicking on a link
    navLinks.forEach(link => {
        link.addEventListener('click', function () {
            navMenu.classList.remove('active');
            navToggle.classList.remove('active');
        });
    });

    // Smooth scrolling for navigation links
    navLinks.forEach(link => {
        link.addEventListener('click', function (e) {
            const href = this.getAttribute('href');
            if (href.startsWith('#')) {
                e.preventDefault();
                const target = document.querySelector(href);
                if (target) {
                    const offsetTop = target.offsetTop - 70; // Account for fixed navbar
                    window.scrollTo({
                        top: offsetTop,
                        behavior: 'smooth'
                    });
                }
            }
        });
    });

    // Search form functionality
    const searchForm = document.getElementById('searchForm');
    if (searchForm) {
        searchForm.addEventListener('submit', function (e) {
            e.preventDefault();
            e.stopPropagation();

            const from = document.getElementById('from').value;
            const to = document.getElementById('to').value;
            const date = document.getElementById('date').value;

            console.log('Search values:', { from, to, date }); // Debug log

            if (from && to && date) {
                // Show loading state
                const searchBtn = searchForm.querySelector('.search-btn');
                const originalText = searchBtn.innerHTML;
                searchBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Searching...';
                searchBtn.disabled = true;

                // Simulate search API call
                setTimeout(() => {
                    // Store search data in localStorage
                    localStorage.setItem('searchData', JSON.stringify({
                        from: from,
                        to: to,
                        date: date,
                        timestamp: new Date().toISOString()
                    }));

                    // Redirect to search results page with parameters
                    const searchUrl = `search.html?from=${from}&to=${to}&date=${date}`;
                    console.log('Redirecting to:', searchUrl); // Debug log
                    window.location.href = searchUrl;
                }, 1500);
            } else {
                alert('Please fill in all search fields');
            }
        });
    }

    // Set minimum date to today for date input
    const dateInput = document.getElementById('date');
    if (dateInput) {
        const today = new Date().toISOString().split('T')[0];
        dateInput.min = today;
        dateInput.value = today; // Set today as default
    }

    // Initialize auth UI is now handled by auth-guard.js

    // User menu functionality
    window.showUserMenu = function () {
        const userData = JSON.parse(localStorage.getItem('user') || '{}');

        if (userData.is_staff) {
            // Admin menu options
            const options = ['Admin Dashboard', 'Profile', 'Logout'];
            const choice = prompt(`Admin Menu\n\nLogged in as ${userData.email}\n\nOptions:\n1. ${options[0]}\n2. ${options[1]}\n3. ${options[2]}\n\nEnter choice number:`);

            switch (choice) {
                case '1':
                    window.location.href = 'admin.html';
                    break;
                case '2':
                    alert(`Admin Profile\n\nEmail: ${userData.email}\nRole: Administrator\nLogin Time: ${new Date().toLocaleString()}`);
                    break;
                case '3':
                    logout();
                    break;
            }
        } else {
            // Regular user menu
            const confirmed = confirm(`Logged in as ${userData.email}\n\nDo you want to logout?`);
            if (confirmed) {
                logout();
            }
        }
    };

    // Enhanced user menu functionality
    function setupEnhancedUserMenu() {
        const userData = localStorage.getItem('user');
        const userMenuContainer = document.getElementById('userMenuContainer');
        const authButtons = document.getElementById('authButtons');
        const userName = document.getElementById('userName');

        if (userData) {
            const user = JSON.parse(userData);

            // Show user menu, hide auth buttons
            if (userMenuContainer) userMenuContainer.style.display = 'block';
            if (authButtons) authButtons.style.display = 'none';

            // Update user name
            if (userName) {
                userName.textContent = user.first_name || user.email.split('@')[0] || 'User';
            }

            // Show Admin link if staff
            const adminLink = document.getElementById('adminPanelLink');
            if (adminLink && (user.is_staff || user.is_superuser)) {
                adminLink.style.display = 'flex';
            }

            // Setup user dropdown
            setupUserDropdown(user);
        } else {
            // Show auth buttons, hide user menu
            if (userMenuContainer) userMenuContainer.style.display = 'none';
            if (authButtons) authButtons.style.display = 'flex';
        }
    }

    // Setup user dropdown functionality
    function setupUserDropdown(userData) {
        const userDropdownBtn = document.getElementById('userDropdownBtn');
        const userDropdownMenu = document.getElementById('userDropdownMenu');
        const myBookingsBtn = document.getElementById('myBookingsBtn');
        const profileBtn = document.getElementById('profileBtn');
        const logoutBtn = document.getElementById('logoutBtn');

        // Toggle dropdown
        if (userDropdownBtn) {
            userDropdownBtn.addEventListener('click', function (e) {
                e.stopPropagation();
                userDropdownMenu.classList.toggle('show');
                userDropdownBtn.classList.toggle('active');
            });
        }

        // Close dropdown when clicking outside
        document.addEventListener('click', function () {
            if (userDropdownMenu) userDropdownMenu.classList.remove('show');
            if (userDropdownBtn) userDropdownBtn.classList.remove('active');
        });

        // My Bookings
        if (myBookingsBtn) {
            myBookingsBtn.addEventListener('click', function (e) {
                e.preventDefault();
                window.location.href = 'dashboard.html#bookings';
            });
        }

        // Profile
        if (profileBtn) {
            profileBtn.addEventListener('click', function (e) {
                e.preventDefault();
                showProfileModal(userData);
            });
        }

        // Logout
        if (logoutBtn) {
            logoutBtn.addEventListener('click', function (e) {
                e.preventDefault();
                logout();
            });
        }
    }

    // Show profile modal
    function showProfileModal(userData) {
        const modal = document.createElement('div');
        modal.className = 'profile-modal';
        modal.innerHTML = `
            <div class="profile-modal-content">
                <div class="profile-header">
                    <h3>User Profile</h3>
                    <button class="close-modal">&times;</button>
                </div>
                <div class="profile-body">
                    <div class="profile-avatar">
                        <i class="fas fa-user-circle"></i>
                    </div>
                    <div class="profile-info">
                        <p><strong>Name:</strong> ${userData.first_name || 'N/A'} ${userData.last_name || ''}</p>
                        <p><strong>Email:</strong> ${userData.email}</p>
                        <p><strong>Role:</strong> ${userData.is_staff ? 'Administrator' : 'User'}</p>
                        <p><strong>Member Since:</strong> ${new Date().toLocaleDateString()}</p>
                    </div>
                </div>
            </div>
        `;

        // Add modal styles
        const style = document.createElement('style');
        style.textContent = `
            .profile-modal {
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0, 0, 0, 0.5);
                display: flex;
                justify-content: center;
                align-items: center;
                z-index: 10000;
            }
            .profile-modal-content {
                background: white;
                border-radius: 16px;
                max-width: 400px;
                width: 90%;
                box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
            }
            .profile-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 20px;
                border-bottom: 1px solid rgba(0, 0, 0, 0.1);
            }
            .profile-header h3 {
                margin: 0;
                color: #111827;
            }
            .close-modal {
                background: none;
                border: none;
                font-size: 24px;
                cursor: pointer;
                color: #6B7280;
            }
            .profile-body {
                padding: 20px;
                text-align: center;
            }
            .profile-avatar {
                font-size: 60px;
                color: #4F46E5;
                margin-bottom: 20px;
            }
            .profile-info p {
                margin: 10px 0;
                text-align: left;
            }
        `;
        document.head.appendChild(style);

        // Add to body and setup close
        document.body.appendChild(modal);

        // Close modal handlers
        modal.querySelector('.close-modal').addEventListener('click', () => {
            document.body.removeChild(modal);
            document.head.removeChild(style);
        });

        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                document.body.removeChild(modal);
                document.head.removeChild(style);
            }
        });
    }

    // Logout functionality
    function logout() {
        localStorage.removeItem('user');
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        location.reload();
    }

    // Initialize enhanced auth UI on page load
    setupEnhancedUserMenu();

    // Testimonial slider
    let currentTestimonial = 0;
    const testimonialCards = document.querySelectorAll('.testimonial-card');
    const dots = document.querySelectorAll('.dot');

    window.showTestimonial = function (index) {
        testimonialCards.forEach((card, i) => {
            card.classList.toggle('active', i === index);
        });

        dots.forEach((dot, i) => {
            dot.classList.toggle('active', i === index);
        });

        currentTestimonial = index;
    };

    // Auto-rotate testimonials
    if (testimonialCards.length > 1) {
        setInterval(() => {
            currentTestimonial = (currentTestimonial + 1) % testimonialCards.length;
            showTestimonial(currentTestimonial);
        }, 5000);
    }

    // Animated counter for statistics
    function animateCounter(element, target, duration = 2000) {
        const start = 0;
        const increment = target / (duration / 16);
        let current = start;

        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }

            if (element.dataset.target && element.dataset.target.includes('000')) {
                element.textContent = Math.floor(current).toLocaleString() + '+';
            } else if (element.textContent.includes('24/7')) {
                element.textContent = '24/7';
            } else if (element.dataset.target === '92') {
                element.textContent = Math.floor(current) + '%';
            } else if (element.dataset.target === '30') {
                element.textContent = Math.floor(current) + '%';
            } else {
                element.textContent = Math.floor(current);
            }
        }, 16);
    }

    // Intersection Observer for animations
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const element = entry.target;

                // Animate counters
                if (element.classList.contains('stat-number') && element.dataset.target) {
                    const target = parseInt(element.dataset.target);
                    animateCounter(element, target);
                    observer.unobserve(element);
                }

                // Add fade-in animation to elements
                if (element.classList.contains('step-card') ||
                    element.classList.contains('pricing-card') ||
                    element.classList.contains('stat-card')) {
                    element.style.opacity = '0';
                    element.style.transform = 'translateY(30px)';
                    element.style.transition = 'all 0.6s ease-out';

                    setTimeout(() => {
                        element.style.opacity = '1';
                        element.style.transform = 'translateY(0)';
                    }, 100);

                    observer.unobserve(element);
                }
            }
        });
    }, observerOptions);

    // Observe elements for animation
    document.querySelectorAll('.stat-number[data-target]').forEach(el => {
        observer.observe(el);
    });

    document.querySelectorAll('.step-card, .pricing-card, .stat-card').forEach(el => {
        observer.observe(el);
    });

    // Live ticker functionality
    // const tickerContent = document.getElementById('tickerContent');
    // if (tickerContent) {
    //     // Clone content for seamless loop
    //     // const tickerItems = tickerContent.innerHTML;
    //     // tickerContent.innerHTML = tickerItems + tickerItems;
    // }

    // Premium upgrade functionality
    const premiumBtn = document.querySelector('.premium-btn');
    if (premiumBtn) {
        premiumBtn.addEventListener('click', function () {
            // Show upgrade confirmation
            const confirmed = confirm('Upgrade to Premium for ₹199/month?\n\nBenefits:\n• 10% extra discount\n• Early low-price access\n• Priority alerts\n• Double loyalty points\n• Exclusive deals');

            if (confirmed) {
                // Show processing state
                const originalText = this.innerHTML;
                this.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
                this.disabled = true;

                // Simulate upgrade process
                setTimeout(() => {
                    this.innerHTML = '<i class="fas fa-check"></i> Upgraded!';
                    this.style.background = 'linear-gradient(135deg, #10B981 0%, #059669 100%)';

                    // Update user data
                    const userData = JSON.parse(localStorage.getItem('userData') || '{}');
                    userData.isPremium = true;
                    userData.upgradeDate = new Date().toISOString();
                    localStorage.setItem('userData', JSON.stringify(userData));

                    setTimeout(() => {
                        alert('Welcome to Premium! You now have access to all premium features.');
                        location.reload();
                    }, 1000);
                }, 2000);
            }
        });
    }

    // Form validation
    function validateEmail(email) {
        const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return re.test(email);
    }

    function validatePassword(password) {
        return password.length >= 6;
    }

    // Add input validation
    const emailInput = document.getElementById('email');
    const passwordInput = document.getElementById('password');

    if (emailInput) {
        emailInput.addEventListener('blur', function () {
            if (this.value && !validateEmail(this.value)) {
                this.style.borderColor = '#EF4444';
                this.title = 'Please enter a valid email address';
            } else {
                this.style.borderColor = '';
                this.title = '';
            }
        });
    }

    if (passwordInput) {
        passwordInput.addEventListener('blur', function () {
            if (this.value && !validatePassword(this.value)) {
                this.style.borderColor = '#EF4444';
                this.title = 'Password must be at least 6 characters';
            } else {
                this.style.borderColor = '';
                this.title = '';
            }
        });
    }

    // Add hover effects to cards
    document.querySelectorAll('.step-card, .pricing-card, .stat-card').forEach(card => {
        card.addEventListener('mouseenter', function () {
            this.style.transform = 'translateY(-5px) scale(1.02)';
        });

        card.addEventListener('mouseleave', function () {
            this.style.transform = '';
        });
    });

    // Keyboard navigation
    document.addEventListener('keydown', function (e) {
        // ESC to close modal
        if (e.key === 'Escape' && authModal && authModal.classList.contains('active')) {
            closeAuthModal();
        }

        // Tab navigation for modal
        if (e.key === 'Tab' && authModal && authModal.classList.contains('active')) {
            const focusableElements = authModal.querySelectorAll('button, input, [href], [tabindex]:not([tabindex="-1"])');
            const firstElement = focusableElements[0];
            const lastElement = focusableElements[focusableElements.length - 1];

            if (e.shiftKey) {
                if (document.activeElement === firstElement) {
                    e.preventDefault();
                    lastElement.focus();
                }
            } else {
                if (document.activeElement === lastElement) {
                    e.preventDefault();
                    firstElement.focus();
                }
            }
        }
    });

    // Performance optimization - debounce scroll events
    function debounce(func, wait) {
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

    // Debounced scroll handler
    const debouncedScrollHandler = debounce(function () {
        // Add any scroll-based animations here
        const scrolled = window.scrollY > 50;
        navbar.classList.toggle('scrolled', scrolled);
    }, 100);

    window.addEventListener('scroll', debouncedScrollHandler);

    // Initialize page animations
    // FAQ Toggle Function
    window.toggleFAQ = function (element) {
        const faqItem = element.parentElement;
        const answer = faqItem.querySelector('.faq-answer');
        const icon = element.querySelector('i');

        // Close all other FAQ items
        document.querySelectorAll('.faq-item').forEach(item => {
            if (item !== faqItem) {
                item.classList.remove('active');
                item.querySelector('.faq-answer').classList.remove('show');
                item.querySelector('.faq-question i').style.transform = 'rotate(0deg)';
            }
        });

        // Toggle current FAQ item
        faqItem.classList.toggle('active');
        answer.classList.toggle('show');

        if (faqItem.classList.contains('active')) {
            icon.style.transform = 'rotate(180deg)';
        } else {
            icon.style.transform = 'rotate(0deg)';
        }
    };

    // Women's Safety Functions
    window.searchWomenBuses = function () {
        // Set search form for women-only buses
        const fromSelect = document.getElementById('from');
        const toSelect = document.getElementById('to');
        const dateInput = document.getElementById('date');

        if (fromSelect && toSelect && dateInput) {
            // Scroll to search form
            document.getElementById('home').scrollIntoView({ behavior: 'smooth' });

            // Add women-only filter indicator
            const searchCard = document.querySelector('.search-card');
            const womenIndicator = document.createElement('div');
            womenIndicator.className = 'women-indicator';
            womenIndicator.innerHTML = `
            <i class="fas fa-shield-alt"></i>
            <span>Women-Only Buses Filtered</span>
        `;
            womenIndicator.style.cssText = `
            background: linear-gradient(135deg, #fdf2f8 0%, #fce7f3 100%);
            color: #ec4899;
            padding: 10px 15px;
            border-radius: 8px;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 8px;
            font-weight: 500;
            font-size: 0.9rem;
        `;

            // Remove existing indicator if present
            const existingIndicator = searchCard.querySelector('.women-indicator');
            if (existingIndicator) {
                existingIndicator.remove();
            }

            searchCard.insertBefore(womenIndicator, searchCard.firstChild);

            // Show notification
            showNotification('Women-only buses filter applied. Your safety is our priority!', 'success');
        }
    };

    window.showSafeRoutes = function () {
        // Show safe routes modal or redirect to search with safe filter
        const safeRoutes = [
            { from: 'mumbai', to: 'pune', safety: '95%' },
            { from: 'bangalore', to: 'chennai', safety: '93%' },
            { from: 'delhi', to: 'jaipur', safety: '94%' },
            { from: 'hyderabad', to: 'vijayawada', safety: '96%' }
        ];

        let routeList = '<div style="max-height: 400px; overflow-y: auto;">';
        safeRoutes.forEach(route => {
            routeList += `
            <div style="padding: 15px; border-bottom: 1px solid #e5e7eb; cursor: pointer;" onclick="selectSafeRoute('${route.from}', '${route.to}')">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong>${route.from.toUpperCase()} → ${route.to.toUpperCase()}</strong>
                        <div style="font-size: 0.9rem; color: #6b7280;">AI Safety Score: ${route.safety}</div>
                    </div>
                    <div style="background: #10b981; color: white; padding: 5px 10px; border-radius: 15px; font-size: 0.8rem;">
                        SAFE ROUTE
                    </div>
                </div>
            </div>
        `;
        });
        routeList += '</div>';

        showModal('Safe Routes - AI Verified', routeList, 'close');
    };

    window.selectSafeRoute = function (from, to) {
        const fromSelect = document.getElementById('from');
        const toSelect = document.getElementById('to');

        if (fromSelect && toSelect) {
            fromSelect.value = from;
            toSelect.value = to;

            // Scroll to search form
            document.getElementById('home').scrollIntoView({ behavior: 'smooth' });

            // Show notification
            showNotification(`Safe route selected: ${from.toUpperCase()} → ${to.toUpperCase()}`, 'success');

            // Close modal
            closeModal();
        }
    };

    // Festival Booking Functions
    window.bookFestival = function (festival) {
        const festivalOffers = {
            diwali: {
                discount: 20,
                message: 'Diwali Special - 20% Early Bird Discount!',
                cities: [
                    { from: 'mumbai', to: 'pune' },
                    { from: 'delhi', to: 'jaipur' },
                    { from: 'bangalore', to: 'chennai' }
                ]
            },
            holi: {
                discount: 15,
                message: 'Holi Special - 15% Group Booking Offer!',
                cities: [
                    { from: 'mumbai', to: 'goa' },
                    { from: 'delhi', to: 'haridwar' },
                    { from: 'kolkata', to: 'puri' }
                ]
            },
            eid: {
                discount: 0,
                message: 'Eid Special - Free Complimentary Meal!',
                cities: [
                    { from: 'delhi', to: 'lucknow' },
                    { from: 'mumbai', to: 'surat' },
                    { from: 'hyderabad', to: 'bangalore' }
                ]
            },
            christmas: {
                discount: 25,
                message: 'Christmas Special - 25% Holiday Super Saver!',
                cities: [
                    { from: 'bangalore', to: 'mysore' },
                    { from: 'chennai', to: 'pondicherry' },
                    { from: 'kolkata', to: 'darjeeling' }
                ]
            }
        };

        const offer = festivalOffers[festival];
        if (!offer) return;

        // Show festival booking modal
        let cityOptions = '';
        offer.cities.forEach(city => {
            cityOptions += `<option value="${city.from}-${city.to}">${city.from.toUpperCase()} → ${city.to.toUpperCase()}</option>`;
        });

        const modalContent = `
        <div style="text-align: center;">
            <h3 style="color: #4F46E5; margin-bottom: 20px;">${offer.message}</h3>
            <div style="background: linear-gradient(135deg, #fef3c7 0%, #fbbf24 100%); color: #92400e; padding: 10px; border-radius: 8px; margin-bottom: 20px; font-weight: 600;">
                🎉 Festival Special Offer - ${offer.discount}% OFF! 🎉
            </div>
            <div style="margin-bottom: 20px;">
                <label style="display: block; margin-bottom: 10px; font-weight: 500;">Select Festival Route:</label>
                <select id="festivalRoute" style="width: 100%; padding: 10px; border: 2px solid #e5e7eb; border-radius: 8px;">
                    <option value="">Choose your route...</option>
                    ${cityOptions}
                </select>
            </div>
            <div style="margin-bottom: 20px;">
                <label style="display: block; margin-bottom: 10px; font-weight: 500;">Travel Date:</label>
                <input type="date" id="festivalDate" style="width: 100%; padding: 10px; border: 2px solid #e5e7eb; border-radius: 8px;" min="${new Date().toISOString().split('T')[0]}">
            </div>
            <button onclick="confirmFestivalBooking('${festival}')" style="background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%); color: white; padding: 12px 30px; border: none; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 16px;">
                🎫 Book Festival Travel
            </button>
        </div>
    `;

        showModal('Festival Special Booking', modalContent, 'confirm');
    };

    window.confirmFestivalBooking = function (festival) {
        const routeSelect = document.getElementById('festivalRoute');
        const dateInput = document.getElementById('festivalDate');

        if (!routeSelect.value || !dateInput.value) {
            showNotification('Please select route and date', 'error');
        }

        // Logout
        if (logoutBtn) {
            logoutBtn.addEventListener('click', function (e) {
                e.preventDefault();
                logout();
            });
            const searchCard = document.querySelector('.search-card');
            const festivalIndicator = document.createElement('div');
            festivalIndicator.className = 'festival-indicator';
            festivalIndicator.innerHTML = `
            <i class="fas fa-gift"></i>
            <span>${festival.toUpperCase()} Special Applied</span>
        `;
            festivalIndicator.style.cssText = `
            background: linear-gradient(135deg, #fef3c7 0%, #fbbf24 100%);
            color: #92400e;
            padding: 10px 15px;
            border-radius: 8px;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 8px;
            font-weight: 500;
            font-size: 0.9rem;
        `;

            // Remove existing indicators
            const existingWomenIndicator = searchCard.querySelector('.women-indicator');
            const existingFestivalIndicator = searchCard.querySelector('.festival-indicator');
            if (existingWomenIndicator) existingWomenIndicator.remove();
            if (existingFestivalIndicator) existingFestivalIndicator.remove();

            searchCard.insertBefore(festivalIndicator, searchCard.firstChild);

            // Close modal
            closeModal();
        }
    };

    // Modal Functions
    window.showModal = function (title, content, action) {
        const existingModal = document.querySelector('.custom-modal');
        if (existingModal) {
            existingModal.remove();
        }

        const modal = document.createElement('div');
        modal.className = 'custom-modal';
        modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal()"></div>
        <div class="modal-content">
            <div class="modal-header">
                <h3>${title}</h3>
                <button class="modal-close" onclick="closeModal()">×</button>
            </div>
            <div class="modal-body">
                ${content}
            </div>
        </div>
    `;

        modal.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        z-index: 3000;
        display: flex;
        align-items: center;
        justify-content: center;
    `;

        document.body.appendChild(modal);
    };

    window.closeModal = function () {
        const modal = document.querySelector('.custom-modal');
        if (modal) {
            modal.remove();
        }
    };

    // Notification Function
    window.showNotification = function (message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'}"></i>
        <span>${message}</span>
    `;

        notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: ${type === 'success' ? 'var(--success-color)' : type === 'error' ? 'var(--danger-color)' : 'var(--primary-color)'};
        color: var(--white);
        padding: 15px 20px;
        border-radius: var(--border-radius);
        display: flex;
        align-items: center;
        gap: 10px;
        z-index: 3000;
        box-shadow: var(--shadow-medium);
        animation: slideIn 0.3s ease-out;
        max-width: 400px;
    `;

        document.body.appendChild(notification);

        // Auto remove after 5 seconds
        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease-out';
            setTimeout(() => notification.remove(), 300);
        }, 5000);
    };

    // Add CSS for modal and notifications
    const additionalStyles = `
    .modal-overlay {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.5);
        backdrop-filter: blur(5px);
    }
    
    .modal-content {
        background: var(--white);
        border-radius: var(--border-radius-lg);
        max-width: 500px;
        width: 90%;
        max-height: 80vh;
        overflow-y: auto;
        box-shadow: var(--shadow-large);
        animation: modalSlideIn 0.3s ease-out;
    }
    
    .modal-header {
        padding: 20px 20px 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #e5e7eb;
    }
    
    .modal-header h3 {
        margin: 0;
        color: var(--text-dark);
    }
    
    .modal-close {
        background: none;
        border: none;
        font-size: 24px;
        cursor: pointer;
        color: var(--text-light);
        padding: 0;
        width: 30px;
        height: 30px;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 50%;
        transition: var(--transition);
    }
    
    .modal-close:hover {
        background: var(--danger-color);
        color: var(--white);
    }
    
    .modal-body {
        padding: 20px;
    }
    
    @keyframes modalSlideIn {
        from {
            opacity: 0;
            transform: translateY(-50px) scale(0.9);
        }
        to {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
    }
    
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;

    const styleSheet = document.createElement('style');
    styleSheet.textContent = additionalStyles;
    document.head.appendChild(styleSheet);

    console.log('SmartBus Landing Page with New Sections Initialized');
});
