// Search Manager for Bus Ticket AI
const searchManager = {
    allBuses: [],
    searchTimeout: null,

    init: function () {
        this.loadFilters();
        this.checkAuthStatus();
        this.handleUrlParams();
        this.setupLiveSearch();
        this.initHorizontalFilters();
    },

    checkAuthStatus: function () {
        // Use auth helper for better authentication management
        if (window.authHelper && window.authHelper.isAuthenticated()) {
            const user = window.authHelper.getCurrentUser();
            const authButtons = document.getElementById('authButtons');
            const userProfile = document.getElementById('userProfile');

            if (user && authButtons && userProfile) {
                authButtons.classList.add('d-none');
                userProfile.classList.remove('d-none');
                
                // Update user name if element exists
                const userNameElement = userProfile.querySelector('.user-name');
                if (userNameElement) {
                    userNameElement.textContent = user.first_name || 'User';
                }
            }
        } else {
            const authButtons = document.getElementById('authButtons');
            const userProfile = document.getElementById('userProfile');
            
            if (authButtons && userProfile) {
                authButtons.classList.remove('d-none');
                userProfile.classList.add('d-none');
            }
        }
    },

    handleUrlParams: function () {
        const urlParams = new URLSearchParams(window.location.search);
        const from = urlParams.get('from') || 'Chennai';
        const to = urlParams.get('to') || 'Bangalore';
        const date = urlParams.get('date') || '2026-03-20';

        const navFrom = document.getElementById('navFrom');
        const navTo = document.getElementById('navTo');
        const navDate = document.getElementById('navDate');

        if (navFrom) navFrom.value = from;
        if (navTo) navTo.value = to;
        if (navDate) navDate.value = date;

        this.updateSummary(from, to, date);
        this.performSearch(from, to, date);
    },

    setupLiveSearch: function () {
        const navFrom = document.getElementById('navFrom');
        const navTo = document.getElementById('navTo');
        const navDate = document.getElementById('navDate');
        const form = document.getElementById('navSearchForm');

        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                const from = navFrom.value.trim();
                const to = navTo.value.trim();
                const date = navDate.value;

                if (from && to && date) {
                    this.updateSummary(from, to, date);
                    this.performSearch(from, to, date);
                }
            });
        }

        // Live search with debouncing
        [navFrom, navTo].forEach(input => {
            if (input) {
                input.addEventListener('input', () => {
                    clearTimeout(this.searchTimeout);
                    this.searchTimeout = setTimeout(() => {
                        this.updateSummary(navFrom.value, navTo.value, navDate.value);
                    }, 500);
                });
            }
        });
    },

    // Initialize Horizontal Filters
    initHorizontalFilters: function () {
        this.setupFilterTags();
        this.setupFilterInputs();
        this.setupSwapButton();
        this.setupSearchButton();
        this.setupResetButton();
    },

    setupFilterTags: function () {
        const filterTags = document.querySelectorAll('.filter-tag');
        filterTags.forEach(tag => {
            tag.addEventListener('click', (e) => {
                // Remove active class from all tags
                filterTags.forEach(t => t.classList.remove('active'));
                // Add active class to clicked tag
                e.target.classList.add('active');
                
                // Apply quick filter
                this.applyQuickFilter(e.target.dataset.filter);
            });
        });
    },

    setupFilterInputs: function () {
        // Setup date input min value
        const dateInput = document.getElementById('filterDate');
        if (dateInput) {
            const today = new Date().toISOString().split('T')[0];
            dateInput.min = today;
            if (!dateInput.value) {
                dateInput.value = today;
            }
        }

        // Setup city suggestions for from/to inputs
        const fromInput = document.getElementById('filterFrom');
        const toInput = document.getElementById('filterTo');

        [fromInput, toInput].forEach(input => {
            if (input) {
                input.addEventListener('focus', () => {
                    this.showCitySuggestions(input);
                });

                input.addEventListener('blur', () => {
                    setTimeout(() => {
                        this.hideCitySuggestions(input);
                    }, 200);
                });

                input.addEventListener('input', () => {
                    this.filterCitySuggestions(input);
                });
            }
        });
    },

    setupSwapButton: function () {
        const swapBtn = document.querySelector('.swap-filter-btn');
        if (swapBtn) {
            swapBtn.addEventListener('click', () => {
                this.swapFilterLocations();
            });
        }
    },

    setupSearchButton: function () {
        const searchBtn = document.querySelector('.search-filter-btn');
        if (searchBtn) {
            searchBtn.addEventListener('click', () => {
                this.applyFilters();
            });
        }
    },

    setupResetButton: function () {
        const resetBtn = document.querySelector('.reset-btn');
        if (resetBtn) {
            resetBtn.addEventListener('click', () => {
                this.resetAllFilters();
            });
        }
    },

    // Filter Functions
    applyQuickFilter: function (filterType) {
        const busTypeSelect = document.getElementById('filterBusType');
        const timeSelect = document.getElementById('filterTime');
        const minPriceInput = document.getElementById('minPrice');
        const maxPriceInput = document.getElementById('maxPrice');

        // Reset all filters first
        this.resetAllFilters();

        switch (filterType) {
            case 'ac':
                if (busTypeSelect) busTypeSelect.value = 'ac';
                break;
            case 'sleeper':
                if (busTypeSelect) busTypeSelect.value = 'sleeper';
                break;
            case 'direct':
                // Add direct filter logic
                break;
            case 'premium':
                if (busTypeSelect) busTypeSelect.value = 'volvo';
                if (minPriceInput) minPriceInput.value = '1000';
                if (maxPriceInput) maxPriceInput.value = '5000';
                break;
            case 'budget':
                if (minPriceInput) minPriceInput.value = '200';
                if (maxPriceInput) maxPriceInput.value = '1000';
                break;
            case 'all':
            default:
                // Already reset
                break;
        }

        // Auto-apply filters
        this.applyFilters();
    },

    swapFilterLocations: function () {
        const fromInput = document.getElementById('filterFrom');
        const toInput = document.getElementById('filterTo');
        
        if (fromInput && toInput) {
            const temp = fromInput.value;
            fromInput.value = toInput.value;
            toInput.value = temp;

            // Add animation effect
            const swapBtn = document.querySelector('.swap-filter-btn');
            swapBtn.style.transform = 'rotate(180deg)';
            setTimeout(() => {
                swapBtn.style.transform = 'rotate(0deg)';
            }, 300);
        }
    },

    applyFilters: function () {
        const from = document.getElementById('filterFrom')?.value;
        const to = document.getElementById('filterTo')?.value;
        const date = document.getElementById('filterDate')?.value;
        const busType = document.getElementById('filterBusType')?.value;
        const time = document.getElementById('filterTime')?.value;
        const minPrice = document.getElementById('minPrice')?.value;
        const maxPrice = document.getElementById('maxPrice')?.value;

        // Validate required fields
        if (!from || !to || !date) {
            this.showNotification('Please fill in From, To, and Date fields', 'error');
            return;
        }

        // Show loading state
        const searchBtn = document.querySelector('.search-filter-btn');
        if (searchBtn) {
            searchBtn.classList.add('loading');
            searchBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Searching...';
        }

        // Build search parameters
        const params = new URLSearchParams({
            from: from,
            to: to,
            date: date
        });

        if (busType) params.append('busType', busType);
        if (time) params.append('time', time);
        if (minPrice) params.append('minPrice', minPrice);
        if (maxPrice) params.append('maxPrice', maxPrice);

        // Simulate search delay
        setTimeout(() => {
            // Redirect to search results with filters
            window.location.href = `search.html?${params.toString()}`;
        }, 1500);
    },

    resetAllFilters: function () {
        // Reset all filter inputs
        const inputs = ['filterFrom', 'filterTo', 'filterBusType', 'filterTime', 'minPrice', 'maxPrice'];
        inputs.forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                if (element.tagName === 'SELECT') {
                    element.value = '';
                } else {
                    element.value = element.id === 'filterFrom' ? 'Chennai' : 
                                  element.id === 'filterTo' ? 'Bangalore' : 
                                  element.id === 'filterDate' ? new Date().toISOString().split('T')[0] : '';
                }
            }
        });

        // Reset quick filter tags
        const filterTags = document.querySelectorAll('.filter-tag');
        filterTags.forEach(tag => {
            tag.classList.remove('active');
        });
        document.querySelector('.filter-tag[data-filter="all"]')?.classList.add('active');

        this.showNotification('Filters reset successfully', 'success');
    },

    // City Suggestions
    showCitySuggestions: function (input) {
        // Implementation for showing city suggestions
        const cities = ['Mumbai', 'Delhi', 'Bangalore', 'Chennai', 'Kolkata', 'Hyderabad', 'Pune', 'Ahmedabad'];
        // This would show a dropdown with city suggestions
    },

    hideCitySuggestions: function (input) {
        // Hide city suggestions dropdown
    },

    filterCitySuggestions: function (input) {
        // Filter city suggestions based on input
    },

    // Notification System
    showNotification: function (message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.innerHTML = `
            <i class="fas fa-${this.getNotificationIcon(type)}"></i>
            <span>${message}</span>
        `;
        
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: ${this.getNotificationColor(type)};
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 8px;
            display: flex;
            align-items: center;
            gap: 0.5rem;
            z-index: 1000;
            animation: slideInRight 0.3s ease;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideOutRight 0.3s ease';
            setTimeout(() => {
                document.body.removeChild(notification);
            }, 300);
        }, 3000);
    },

    getNotificationIcon: function (type) {
        const icons = {
            'success': 'check-circle',
            'error': 'exclamation-circle',
            'info': 'info-circle',
            'warning': 'exclamation-triangle'
        };
        return icons[type] || 'info-circle';
    },

    getNotificationColor: function (type) {
        const colors = {
            'success': '#10b981',
            'error': '#ef4444',
            'info': '#3b82f6',
            'warning': '#f59e0b'
        };
        return colors[type] || '#3b82f6';
    },

    // Global functions for HTML onclick handlers
    swapFilterLocations: function() {
        this.swapFilterLocations();
    }.bind(searchManager),

    applyFilters: function() {
        this.applyFilters();
    }.bind(searchManager),

    resetAllFilters: function() {
        this.resetAllFilters();
    }.bind(searchManager),

        const triggerSearch = () => {
            if (this.searchTimeout) clearTimeout(this.searchTimeout);
            this.searchTimeout = setTimeout(() => {
                const from = navFrom.value;
                const to = navTo.value;
                const date = navDate.value;

                if (from && to && date) {
                    // Update URL without reload
                    const newUrl = `${window.location.pathname}?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&date=${encodeURIComponent(date)}`;
                    window.history.pushState({ path: newUrl }, '', newUrl);

                    this.updateSummary(from, to, date);
                    this.performSearch(from, to, date);
                }
            }, 500); // 500ms debounce
        };

        if (navFrom) navFrom.addEventListener('input', triggerSearch);
        if (navTo) navTo.addEventListener('input', triggerSearch);
        if (navDate) navDate.addEventListener('change', triggerSearch);

        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                triggerSearch();
            });
        }
    },

    updateSummary: function (from, to, date) {
        const routeEl = document.getElementById('journeyRoute');
        const dateEl = document.getElementById('summaryDate');

        if (routeEl) routeEl.innerHTML = `<i class="fas fa-route me-2"></i> ${from} <i class="fas fa-arrow-right-long mx-3 text-primary"></i> ${to}`;

        if (dateEl) {
            const formattedDate = new Date(date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
            dateEl.innerHTML = `<i class="far fa-calendar-alt me-1"></i> ${formattedDate}`;
        }
    },

    performSearch: async function (from, to, date) {
        // Show loading
        const loadingState = document.getElementById('loadingState');
        const busListContainer = document.getElementById('busListContainer');
        const noResults = document.getElementById('noResults');
        const busCount = document.getElementById('busCount');

        if (loadingState) {
            loadingState.innerHTML = `<div class="loading-spinner mx-auto mb-3"></div><p class="text-muted fw-bold">Finding the best rides for you...</p>`;
            loadingState.classList.remove('d-none');
        }
        if (busListContainer) busListContainer.innerHTML = '';
        if (noResults) noResults.classList.add('d-none');
        if (busCount) busCount.textContent = '...';

        try {
            const response = await api.searchBuses(from, to, date);

            if (loadingState) loadingState.classList.add('d-none');

            if (response && response.buses && Array.isArray(response.buses) && response.buses.length > 0) {
                this.allBuses = response.buses;
                if (busCount) busCount.textContent = this.allBuses.length;
                this.renderBuses(this.allBuses);
                this.setupSorting(); // Initialize sorting after results are loaded
            } else {
                if (busCount) busCount.textContent = '0';
                if (noResults) noResults.classList.remove('d-none');
            }
        } catch (error) {
            console.error('Search error:', error);
            if (loadingState) loadingState.classList.add('d-none');
            if (busCount) busCount.textContent = '0';

            // Show error message
            if (busListContainer) {
                busListContainer.innerHTML = `
                    <div class="alert alert-danger text-center p-4 rounded-4 border-0 shadow-sm mt-3">
                        <i class="fas fa-exclamation-triangle fa-2x mb-3 d-block"></i>
                        <h5 class="fw-bold">Search Interaction Failed</h5>
                        <p class="mb-0 text-muted">${error.message || 'The AI engine is currently busy. Please try again in a moment.'}</p>
                    </div>
                `;
            }
        }
    },

    setupSorting: function () {
        const sortOptions = document.querySelectorAll('.sort-option');
        sortOptions.forEach(opt => {
            opt.addEventListener('click', (e) => {
                // Remove active class from others
                sortOptions.forEach(o => {
                    o.classList.remove('text-primary');
                    o.classList.add('text-muted');
                });
                // Add active class
                opt.classList.remove('text-muted');
                opt.classList.add('text-primary');

                const sortType = opt.textContent.trim().toLowerCase();
                this.sortBuses(sortType);
            });
        });
    },

    sortBuses: function (type) {
        let sorted = [...this.allBuses];
        if (type.includes('cheapest')) {
            sorted.sort((a, b) => this.getDisplayPrice(a) - this.getDisplayPrice(b));
        } else if (type.includes('arrival')) {
            sorted.sort((a, b) => new Date(a.arrival_time) - new Date(b.arrival_time));
        } else if (type.includes('departure')) {
            sorted.sort((a, b) => new Date(a.departure_time) - new Date(b.departure_time));
        } else if (type.includes('ratings')) {
            sorted.sort((a, b) => parseFloat(b.bus.agency.rating) - parseFloat(a.bus.agency.rating));
        }
        this.renderBuses(sorted);
    },

    getDisplayPrice: function (schedule) {
        const livePrice = parseFloat(
            schedule.current_price
            ?? schedule.pricing_preview?.final_price
            ?? schedule.base_price
            ?? 0
        );
        return Number.isFinite(livePrice) ? livePrice : 0;
    },


    renderBuses: function (buses) {
        const container = document.getElementById('busListContainer');
        container.innerHTML = '';

        buses.forEach((schedule) => {
            const bus = schedule.bus;
            const card = document.createElement('div');
            card.className = 'bus-card';

            // Format Times
            const depTime = new Date(schedule.departure_time);
            const arrTime = new Date(schedule.arrival_time);
            const durationMs = arrTime - depTime;
            const durationHrs = Math.floor(durationMs / (1000 * 60 * 60));
            const durationMins = Math.floor((durationMs % (1000 * 60 * 60)) / (1000 * 60));

            const depStr = depTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
            const arrStr = arrTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
            const durationStr = `${durationHrs}h ${durationMins}m`;

            // Amenities
            const amenitiesList = Array.isArray(bus.amenities) ? bus.amenities : [];
            const amenitiesHtml = amenitiesList.slice(0, 5).map(a => {
                let icon = 'fa-check-circle';
                let label = a;
                const lowerA = a.toLowerCase();
                if (lowerA.includes('wifi')) { icon = 'fa-wifi'; label = 'WiFi'; }
                else if (lowerA.includes('charg')) { icon = 'fa-plug'; label = 'Power'; }
                else if (lowerA.includes('water')) { icon = 'fa-bottle-water'; label = 'Water'; }
                else if (lowerA.includes('blanket')) { icon = 'fa-rug'; label = 'Blanket'; }
                else if (lowerA.includes('track') || lowerA.includes('gps')) { icon = 'fa-location-dot'; label = 'Live GPS'; }
                return `<span class="amenity-icon"><i class="fas ${icon}"></i> ${label}</span>`;
            }).join('');

            // Price & Demand
            const currentPrice = this.getDisplayPrice(schedule);
            const basePrice = parseFloat(schedule.base_price || 0);
            const price = currentPrice.toFixed(0);
            let priceBadge = '';

            // Simulate demand based on available seats
            const occupancy = ((bus.total_seats - schedule.available_seats) / bus.total_seats);
            if (occupancy > 0.8) {
                priceBadge = `<div class="demand-badge demand-high"><i class="fas fa-fire-flame-curved me-1"></i>Filling Fast</div>`;
            } else if (occupancy < 0.2) {
                priceBadge = `<div class="demand-badge demand-low"><i class="fas fa-bolt-lightning me-1"></i>Early Bird Deal</div>`;
            }
            if (currentPrice > basePrice) {
                priceBadge = `<div class="demand-badge demand-high"><i class="fas fa-calendar-star me-1"></i>Holiday pricing</div>`;
            } else if (currentPrice < basePrice) {
                priceBadge = `<div class="demand-badge demand-low"><i class="fas fa-tags me-1"></i>Early event offer</div>`;
            }

            const baseFareNote = `<div class="text-muted small mt-2">Base fare Rs.${basePrice.toFixed(0)}</div>`;

            // HTML Structure
            card.innerHTML = `
                ${priceBadge}
                <div class="bus-card-header d-flex justify-content-between align-items-center">
                    <div>
                        <div class="operator-name">${bus.agency.name}</div>
                        <div class="bus-type">${bus.bus_type.replace(/_/g, ' ')}</div>
                    </div>
                    <div>
                        <div class="rating-badge"><i class="fas fa-star me-1"></i> ${bus.agency.rating}</div>
                        <div class="text-muted small text-end mt-1" style="font-weight: 600;">${bus.total_seats} Total Seats</div>
                    </div>
                </div>
                <div class="bus-card-body">
                    <div class="row align-items-center">
                        <div class="col-md-9">
                            <div class="time-section">
                                <div class="time-box">
                                    <div class="time-text">${depStr}</div>
                                    <div class="city-text">${bus.route ? bus.route.source : 'Source'}</div>
                                </div>
                                <div class="duration-line">
                                    <div class="bus-icon-path">
                                        <i class="fas fa-bus-simple"></i>
                                    </div>
                                    <span class="duration-text">${durationStr}</span>
                                </div>
                                <div class="time-box">
                                    <div class="time-text">${arrStr}</div>
                                    <div class="city-text">${bus.route ? bus.route.destination : 'Dest'}</div>
                                </div>
                            </div>
                            <div class="amenities-row">
                                ${amenitiesHtml}
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="price-section">
                                <div class="seats-left">${schedule.available_seats} Seats Left</div>
                                <div class="price-box text-center">
                                    <span class="price-label">Starts at</span>
                                    <div class="price-value">₹${price}</div>
                                    ${baseFareNote}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="bus-card-footer">
                    <button class="btn btn-view-seats" onclick="viewSeats('${schedule.id}')">
                        <i class="far fa-eye me-1"></i> View Seat Layout
                    </button>
                    <button class="btn btn-book" onclick="bookNow('${schedule.id}')">
                        Book Ticket <i class="fas fa-arrow-right ms-2"></i>
                    </button>
                </div>
            `;
            container.appendChild(card);
        });
    },

    filterBuses: function () {
        const activeTypes = Array.from(document.querySelectorAll('#collapseType input:checked')).map(cb => cb.value.toLowerCase());
        const activeTimes = Array.from(document.querySelectorAll('#collapseTime input:checked')).map(cb => cb.value);
        const activeRatings = Array.from(document.querySelectorAll('#collapseRating input:checked')).map(cb => parseFloat(cb.value));
        const maxPrice = parseFloat(document.getElementById('priceRange').value);

        const filtered = this.allBuses.filter(schedule => {
            const bus = schedule.bus;
            const price = this.getDisplayPrice(schedule);

            // Type
            if (activeTypes.length > 0) {
                const typeMatch = activeTypes.some(type => bus.bus_type.toLowerCase().includes(type));
                if (!typeMatch) return false;
            }

            // Time
            if (activeTimes.length > 0) {
                const depDate = new Date(schedule.departure_time);
                const hour = depDate.getHours();
                let timeCategory = '';
                if (hour >= 6 && hour < 12) timeCategory = 'morning';
                else if (hour >= 12 && hour < 18) timeCategory = 'afternoon';
                else if (hour >= 18 && hour < 24) timeCategory = 'evening';
                else timeCategory = 'Late Night';

                if (timeCategory === 'Late Night' && !activeTimes.includes('Late Night')) return false;
                if (timeCategory !== 'Late Night' && !activeTimes.includes(timeCategory)) return false;
            }

            // Rating
            if (activeRatings.length > 0) {
                const minRating = Math.min(...activeRatings);
                if (parseFloat(bus.agency.rating) < minRating) return false;
            }

            // Price
            if (price > maxPrice) return false;

            return true;
        });

        this.renderBuses(filtered);
        document.getElementById('busCount').textContent = filtered.length;
    },

    loadFilters: function () {
        // Add event listeners
        const inputs = document.querySelectorAll('.filter-sidebar input');
        inputs.forEach(input => {
            input.addEventListener('change', () => this.filterBuses());
        });

        // Price Slider
        const slider = document.getElementById('priceRange');
        if (slider) {
            slider.addEventListener('input', (e) => {
                document.getElementById('priceValue').textContent = e.target.value;
                this.filterBuses();
            });
        }
    }
};

// Global Functions
function bookNow(busId) {
    const user = localStorage.getItem('user');
    if (!user) {
        const loginModal = new bootstrap.Modal(document.getElementById('loginModal'));
        loginModal.show();
    } else {
        window.location.href = `seat-selection.html?scheduleId=${busId}`;
    }
}

function viewSeats(busId) {
    window.location.href = `seat-selection.html?scheduleId=${busId}`;
}

function toggleSearchModify() {
    const navSearch = document.getElementById('navSearchForm');
    if (navSearch.style.display === 'none') {
        navSearch.style.display = 'flex';
    } else {
        navSearch.style.display = 'none';
        document.getElementById('navFrom').focus();
    }
}

function toggleMobileFilters() {
    const sidebar = document.getElementById('filterSidebar');
    sidebar.classList.toggle('active');

    if (sidebar.classList.contains('active')) {
        const backdrop = document.createElement('div');
        backdrop.id = 'filterBackdrop';
        backdrop.style.position = 'fixed';
        backdrop.style.top = 0;
        backdrop.style.left = 0;
        backdrop.style.width = '100%';
        backdrop.style.height = '100%';
        backdrop.style.background = 'rgba(0,0,0,0.5)';
        backdrop.style.zIndex = 1040;
        backdrop.onclick = () => {
            sidebar.classList.remove('active');
            backdrop.remove();
        };
        document.body.appendChild(backdrop);
    } else {
        const backdrop = document.getElementById('filterBackdrop');
        if (backdrop) backdrop.remove();
    }
}

function logout() {
    localStorage.removeItem('user');
    window.location.reload();
}

function clearFilters() {
    document.querySelectorAll('.filter-sidebar input[type="checkbox"]').forEach(cb => cb.checked = false);
    document.getElementById('priceRange').value = 3000;
    document.getElementById('priceValue').textContent = 3000;
    searchManager.filterBuses();
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    searchManager.init();
});
