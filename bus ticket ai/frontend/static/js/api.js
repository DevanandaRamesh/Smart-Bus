;(function () {
    class BusTicketAPI {
        constructor() {
            this.baseURL = '/api';
            this.token = localStorage.getItem('accessToken');
            this.refreshToken = localStorage.getItem('refreshToken');
        }

        getCookie(name) {
            let cookieValue = null;
            if (!document.cookie) {
                return cookieValue;
            }

            const cookies = document.cookie.split(';');
            for (const cookie of cookies) {
                const trimmed = cookie.trim();
                if (trimmed.startsWith(`${name}=`)) {
                    cookieValue = decodeURIComponent(trimmed.substring(name.length + 1));
                    break;
                }
            }
            return cookieValue;
        }

        getAuthHeaders() {
            const headers = {
                'X-CSRFToken': this.getCookie('csrftoken'),
            };

            if (this.token) {
                headers.Authorization = `Bearer ${this.token}`;
            }

            return headers;
        }

        getRequestConfig(options = {}) {
            const config = {
                method: options.method || 'GET',
                cache: options.cache || 'default',
                headers: {
                    ...this.getAuthHeaders(),
                    ...(options.headers || {}),
                },
            };

            if (options.body !== undefined) {
                if (options.body instanceof FormData) {
                    config.body = options.body;
                    delete config.headers['Content-Type'];
                } else if (typeof options.body === 'string') {
                    config.body = options.body;
                    config.headers['Content-Type'] = config.headers['Content-Type'] || 'application/json';
                } else {
                    config.body = JSON.stringify(options.body);
                    config.headers['Content-Type'] = config.headers['Content-Type'] || 'application/json';
                }
            }

            return config;
        }

        async handleResponse(response) {
            if (response.status === 204) {
                return null;
            }

            const contentType = response.headers.get('content-type') || '';
            const isJson = contentType.includes('application/json');
            const data = isJson ? await response.json() : await response.text();

            if (!response.ok) {
                let errorMessage = '';
                if (isJson && data) {
                    errorMessage =
                        data.error ||
                        data.message ||
                        data.detail ||
                        data.non_field_errors?.[0];
                    if (!errorMessage && typeof data === 'object') {
                        const firstKey = Object.keys(data)[0];
                        const firstValue = data[firstKey];
                        errorMessage = Array.isArray(firstValue) ? firstValue[0] : firstValue;
                    }
                } else if (typeof data === 'string') {
                    errorMessage = data;
                }

                const fallback = `API Error: ${response.status} ${response.statusText}`;
                throw new Error(errorMessage || fallback);
            }

            return data;
        }

        async refreshAccessToken() {
            if (!this.refreshToken) {
                return false;
            }

            try {
                const response = await fetch(`${this.baseURL}/auth/refresh/`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ refresh: this.refreshToken }),
                });

                if (!response.ok) {
                    this.clearSession();
                    return false;
                }

                const data = await response.json();
                this.token = data.access;
                localStorage.setItem('accessToken', this.token);
                return true;
            } catch (error) {
                console.error('Token refresh failed:', error);
                this.clearSession();
                return false;
            }
        }

        async request(endpoint, options = {}) {
            const url = `${this.baseURL}${endpoint}`;
            const config = this.getRequestConfig(options);

            try {
                let response = await fetch(url, config);
                if (response.status === 401 && this.refreshToken) {
                    const refreshed = await this.refreshAccessToken();
                    if (refreshed) {
                        const retryConfig = this.getRequestConfig(options);
                        response = await fetch(url, retryConfig);
                    }
                }

                return await this.handleResponse(response);
            } catch (error) {
                if (error.message && error.message.includes('token_not_valid')) {
                    this.clearSession();
                }
                throw error;
            }
        }

        clearSession() {
            localStorage.removeItem('accessToken');
            localStorage.removeItem('refreshToken');
            localStorage.removeItem('user');
            this.token = null;
            this.refreshToken = null;
        }

        isAuthenticated() {
            return Boolean(this.token);
        }

        getCurrentUser() {
            const rawUser = localStorage.getItem('user');
            return rawUser ? JSON.parse(rawUser) : null;
        }

        setCurrentUser(user) {
            if (!user) {
                localStorage.removeItem('user');
                return;
            }
            localStorage.setItem('user', JSON.stringify(user));
        }

        updateStoredUser(userData) {
            const currentUser = this.getCurrentUser() || {};
            const nextUser = { ...currentUser, ...userData };
            this.setCurrentUser(nextUser);
            return nextUser;
        }

        async login(email, password) {
            const data = await this.request('/auth/login/', {
                method: 'POST',
                body: { email, password },
            });
            this.token = data.access;
            this.refreshToken = data.refresh;
            localStorage.setItem('accessToken', this.token);
            localStorage.setItem('refreshToken', this.refreshToken);
            this.setCurrentUser(data.user);
            return data;
        }

        async register(userData) {
            const data = await this.request('/auth/register/', {
                method: 'POST',
                body: userData,
            });
            this.token = data.access;
            this.refreshToken = data.refresh;
            localStorage.setItem('accessToken', this.token);
            localStorage.setItem('refreshToken', this.refreshToken);
            this.setCurrentUser(data.user);
            return data;
        }

        async logout() {
            try {
                if (this.refreshToken) {
                    await this.request('/auth/logout/', {
                        method: 'POST',
                        body: { refresh: this.refreshToken },
                    });
                }
            } catch (error) {
                console.warn('Logout request failed:', error);
            } finally {
                this.clearSession();
            }
        }

        async getProfile() {
            const user = await this.request('/auth/profile/');
            this.setCurrentUser(user);
            return user;
        }

        async updateProfile(profileData) {
            const user = await this.request('/auth/profile/', {
                method: 'PATCH',
                body: profileData,
            });
            this.setCurrentUser(user);
            return user;
        }

        async getUserStats() {
            return this.request('/user/stats/');
        }

        async getUserBookings() {
            return this.request('/booking/my_bookings/');
        }

        async getUpcomingTrips() {
            return this.request('/booking/upcoming/');
        }

        async cancelBooking(bookingId, reason = '') {
            return this.request(`/booking/${bookingId}/cancel/`, {
                method: 'POST',
                body: { reason },
            });
        }

        async getBooking(bookingId) {
            return this.request(`/booking/${bookingId}/`);
        }

        async createBooking(bookingData) {
            return this.request('/booking/create/', {
                method: 'POST',
                body: bookingData,
            });
        }

        async getSchedule(scheduleId) {
            const refreshToken = Date.now();
            return this.request(`/schedule/${scheduleId}/?_=${refreshToken}`, {
                cache: 'no-store',
                headers: {
                    'Cache-Control': 'no-cache',
                    Pragma: 'no-cache',
                },
            });
        }

        async searchBuses(source, destination, travelDate, passengers = 1) {
            return this.request('/search/buses/', {
                method: 'POST',
                body: {
                    source,
                    destination,
                    travel_date: travelDate,
                    passengers,
                },
            });
        }

        async getFeaturedSchedules(limit = 6) {
            const query = new URLSearchParams({ limit: String(limit) }).toString();
            return this.request(`/search/featured/${query ? `?${query}` : ''}`);
        }

        async getPlaceOptions(query = '', limit = '') {
            const params = new URLSearchParams();
            if (query) params.set('q', query);
            if (limit) params.set('limit', String(limit));
            return this.request(`/search/places/${params.toString() ? `?${params.toString()}` : ''}`);
        }

        async calculatePrice(scheduleId, userId = null) {
            const body = { schedule_id: scheduleId };
            if (userId) {
                body.user_id = userId;
            }
            return this.request('/pricing/calculate/', {
                method: 'POST',
                body,
            });
        }

        async getNotifications() {
            return this.request('/notifications/');
        }

        async markNotificationRead(notificationId) {
            return this.request(`/notifications/${notificationId}/read/`, {
                method: 'POST',
            });
        }

        async getLoyaltyDetails() {
            return this.request('/loyalty/');
        }

        async getSavedRoutes() {
            return this.request('/saved-routes/');
        }

        async getFavoriteBuses() {
            return this.request('/favorite-buses/');
        }

        async saveRoute(routeData) {
            return this.request('/saved-routes/', {
                method: 'POST',
                body: routeData,
            });
        }

        async deleteSavedRoute(savedRouteId) {
            return this.request(`/saved-routes/${savedRouteId}/`, {
                method: 'DELETE',
            });
        }

        async getMembershipDetails() {
            return this.request('/membership/');
        }

        async upgradeMembership(plan, paymentMethod = '', gatewayResponse = {}) {
            const body = { plan }
            if (paymentMethod) {
                body.payment_method = paymentMethod
            }
            if (gatewayResponse && typeof gatewayResponse === 'object' && Object.keys(gatewayResponse).length) {
                body.gateway_response = gatewayResponse
            }
            return this.request('/membership/', {
                method: 'POST',
                body,
            });
        }

        async getRoutes() {
            return this.request('/routes/');
        }

        async getAgencies() {
            return this.request('/search/agencies/');
        }

        async createRoute(routeData) {
            return this.request('/routes/', {
                method: 'POST',
                body: routeData,
            });
        }

        async updateRoute(routeId, routeData) {
            return this.request(`/routes/${routeId}/`, {
                method: 'PUT',
                body: routeData,
            });
        }

        async getRoute(routeId) {
            return this.request(`/routes/${routeId}/`);
        }

        async getOwnerBuses() {
            return this.request('/buses/');
        }

        async createBus(busData) {
            return this.request('/buses/', {
                method: 'POST',
                body: busData,
            });
        }

        async updateBus(busId, busData) {
            return this.request(`/buses/${busId}/`, {
                method: 'PUT',
                body: busData,
            });
        }

        async deleteBus(busId) {
            return this.request(`/buses/${busId}/`, {
                method: 'DELETE',
            });
        }

        async getSeatAvailability(busId) {
            return this.request(`/buses/${busId}/seats/`);
        }

        async updateSeatAvailability(busId, seatData) {
            return this.request(`/buses/${busId}/seats/`, {
                method: 'POST',
                body: seatData,
            });
        }

        async getOwnerStats() {
            return this.request('/owner/stats/');
        }

        async getOwnerPayments() {
            return this.request('/owner/payments/');
        }

        async getOwnerBookings() {
            return this.request('/owner/bookings/');
        }

        async getAdminBuses() {
            return this.request('/buses/');
        }

        async getAdminRoutes() {
            return this.request('/routes/');
        }

        async getAdminBookings(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/owner/bookings/${query ? `?${query}` : ''}`);
        }

        async getAdminPayments(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/owner/payments/${query ? `?${query}` : ''}`);
        }

        async getOwnerUpcomingTrips(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/owner/upcoming-trips/${query ? `?${query}` : ''}`);
        }

        async getOwnerDemandForecast(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/owner/demand-forecast/${query ? `?${query}` : ''}`);
        }

        async getOwnerStops(busId) {
            return this.request(`/owner/buses/${busId}/stops/`);
        }

        async saveOwnerStops(busId, routeId, stops) {
            return this.request(`/owner/buses/${busId}/stops/`, {
                method: 'POST',
                body: {
                    route_id: routeId,
                    stops,
                },
            });
        }

        async updateStopStatus(stopId, payload) {
            return this.request(`/owner/stops/${stopId}/status/`, {
                method: 'PATCH',
                body: payload,
            });
        }

        async getAdminStats() {
            return this.request('/admin/stats/');
        }

        async getDemandAnalytics() {
            return this.request('/admin/demand_analytics/');
        }

        async updatePricingRules(rules) {
            return this.request('/admin/update_pricing_rule/', {
                method: 'POST',
                body: { rules },
            });
        }

        async getPeakDays(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/peak-days/${query ? `?${query}` : ''}`);
        }

        async createPeakDay(data) {
            return this.request('/peak-days/', { method: 'POST', body: data });
        }

        async updatePeakDay(id, data) {
            return this.request(`/peak-days/${id}/`, { method: 'PATCH', body: data });
        }

        async deletePeakDay(id) {
            return this.request(`/peak-days/${id}/`, { method: 'DELETE' });
        }

        async getPricingRules(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/pricing-rules/${query ? `?${query}` : ''}`);
        }

        async createPricingRule(data) {
            return this.request('/pricing-rules/', { method: 'POST', body: data });
        }

        async updatePricingRule(id, data) {
            return this.request(`/pricing-rules/${id}/`, { method: 'PATCH', body: data });
        }

        async deletePricingRule(id) {
            return this.request(`/pricing-rules/${id}/`, { method: 'DELETE' });
        }

        async getAdminUsers(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/admin/users/${query ? `?${query}` : ''}`);
        }

        async updateAdminUser(userId, payload) {
            return this.request(`/admin/users/${userId}/`, {
                method: 'PATCH',
                body: payload,
            });
        }

        async getFraudAlerts(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/admin/fraud-alerts/${query ? `?${query}` : ''}`);
        }

        async resolveFraudAlert(alertId, resolutionNotes) {
            return this.request(`/admin/fraud-alerts/${alertId}/resolve/`, {
                method: 'POST',
                body: { resolution_notes: resolutionNotes },
            });
        }

        async getAdminNotifications(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/admin/notifications/${query ? `?${query}` : ''}`);
        }

        async getAdminReport(period = 'monthly') {
            const query = new URLSearchParams({ period }).toString();
            return this.request(`/admin/reports/?${query}`);
        }

        async broadcastAdminNotification(payload) {
            return this.request('/admin/notifications/', {
                method: 'POST',
                body: payload,
            });
        }

        async getMLDashboard() {
            return this.request('/ml/dashboard/');
        }

        async getMLInsights() {
            return this.request('/ml/insights/');
        }

        async getMLPerformance(params = {}) {
            const query = new URLSearchParams(params).toString();
            return this.request(`/ml/performance/${query ? `?${query}` : ''}`);
        }

        async testMLModels() {
            return this.request('/ml/test-models/', {
                method: 'POST',
            });
        }

        async triggerMLRetraining() {
            return this.request('/ml/trigger-retraining/', {
                method: 'POST',
            });
        }
    }

    function formatCurrency(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            maximumFractionDigits: 0,
        }).format(Number(amount) || 0);
    }

    function formatDate(dateString) {
        if (!dateString) return '--';
        const date = new Date(dateString);
        return date.toLocaleDateString('en-IN', {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
        });
    }

    function formatTime(dateString) {
        if (!dateString) return '--';
        const date = new Date(dateString);
        return date.toLocaleTimeString('en-IN', {
            hour: '2-digit',
            minute: '2-digit',
            hour12: true,
        }).replace(/\b(am|pm|AM|PM)\s+(am|pm|AM|PM)\b/i, '$1');
    }

    function formatDuration(hours) {
        const numeric = Number(hours) || 0;
        const wholeHours = Math.floor(numeric);
        const minutes = Math.round((numeric - wholeHours) * 60);
        return `${wholeHours}h ${minutes}m`;
    }

    function getDemandLevelColor(level) {
        const colors = {
            low: 'success',
            medium: 'warning',
            high: 'danger',
            very_high: 'dark',
            unknown: 'secondary',
        };
        return colors[String(level || '').toLowerCase()] || 'secondary';
    }

    function getDemandLevelBadge(level) {
        const normalized = String(level || '').replace(/_/g, ' ').trim();
        return normalized ? normalized.replace(/\b\w/g, (char) => char.toUpperCase()) : 'Unknown Demand';
    }

    function showLoading(element, content = '<div class="text-center py-4">Loading...</div>') {
        if (element) {
            element.innerHTML = content;
        }
    }

    function hideLoading(element, content = '') {
        if (element) {
            element.innerHTML = content;
        }
    }

    function showAlert(message, type = 'info', duration = 5000) {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show alert-custom`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" aria-label="Close"></button>
        `;

        const closeButton = alertDiv.querySelector('.btn-close');
        closeButton?.addEventListener('click', () => alertDiv.remove());

        const container = document.querySelector('.container, .content-wrapper, .main-content');
        if (container) {
            container.prepend(alertDiv);
            window.setTimeout(() => {
                alertDiv.remove();
            }, duration);
        } else {
            window.alert(message);
        }
    }

    function showModal(modalId) {
        const modalElement = document.getElementById(modalId);
        if (!modalElement) return;

        if (window.bootstrap?.Modal) {
            const modal = new window.bootstrap.Modal(modalElement);
            modal.show();
            return;
        }

        modalElement.classList.add('active');
        modalElement.style.display = 'flex';
    }

    function hideModal(modalId) {
        const modalElement = document.getElementById(modalId);
        if (!modalElement) return;

        if (window.bootstrap?.Modal) {
            const modal = window.bootstrap.Modal.getInstance(modalElement);
            modal?.hide();
            return;
        }

        modalElement.classList.remove('active');
        modalElement.style.display = 'none';
    }

    function validateEmail(email) {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    }

    function validatePhone(phone) {
        return /^[6-9]\d{9}$/.test(String(phone || '').trim());
    }

    function generateSeatLayout(totalSeats, occupiedSeats = []) {
        const normalizedOccupied = new Set((occupiedSeats || []).map((seat) => String(seat)));
        const layout = [];
        const seatsPerRow = 4;
        const rows = Math.ceil((Number(totalSeats) || 0) / seatsPerRow);

        for (let row = 0; row < rows; row += 1) {
            const rowSeats = [];
            for (let column = 0; column < seatsPerRow; column += 1) {
                const seatNumber = row * seatsPerRow + column + 1;
                if (seatNumber > totalSeats) break;
                rowSeats.push({
                    number: String(seatNumber),
                    isOccupied: normalizedOccupied.has(String(seatNumber)),
                    isSelected: false,
                });
            }
            layout.push(rowSeats);
        }

        return layout;
    }

    function calculateBookingSummary(priceInfo, selectedSeats, passengerCount) {
        const basePrice = Number(priceInfo?.base_price || 0) * passengerCount;
        const dynamicPrice = Number(priceInfo?.predicted_price || 0) * passengerCount;
        const finalPrice = Number(priceInfo?.final_price || 0) * passengerCount;
        const totalDiscount = basePrice - finalPrice;

        return {
            basePrice,
            dynamicPrice,
            finalPrice,
            totalDiscount,
            discountPercentage: basePrice ? ((totalDiscount / basePrice) * 100).toFixed(1) : '0.0',
            selectedSeats: selectedSeats.length,
            passengerCount,
            pricePerSeat: selectedSeats.length ? finalPrice / selectedSeats.length : 0,
        };
    }

    const api = window.api || new BusTicketAPI();

    window.BusTicketAPI = BusTicketAPI;
    window.api = api;
    window.formatCurrency = formatCurrency;
    window.formatDate = formatDate;
    window.formatTime = formatTime;
    window.formatDuration = formatDuration;
    window.getDemandLevelColor = getDemandLevelColor;
    window.getDemandLevelBadge = getDemandLevelBadge;
    window.showLoading = showLoading;
    window.hideLoading = hideLoading;
    window.showAlert = showAlert;
    window.showModal = showModal;
    window.hideModal = hideModal;
    window.validateEmail = validateEmail;
    window.validatePhone = validatePhone;
    window.generateSeatLayout = generateSeatLayout;
    window.calculateBookingSummary = calculateBookingSummary;
})();
