;(function () {
    const ownerConfig = window.ownerPortalConfig || {};
    const currentTab = ownerConfig.initialTab || document.body.dataset.ownerTab || 'dashboard';
    const amenityOptions = [
        { value: 'wifi', label: 'Wi-Fi' },
        { value: 'charging', label: 'Charging Port' },
        { value: 'water', label: 'Water Bottle' },
        { value: 'blankets', label: 'Blanket' },
        { value: 'reading_light', label: 'Reading Light' },
        { value: 'cctv', label: 'CCTV' },
        { value: 'ac', label: 'Air Conditioning' },
    ];

    const state = {
        stats: null,
        buses: [],
        routes: [],
        placeOptions: [],
        bookings: [],
        upcomingTrips: [],
        demandForecast: null,
        notifications: [],
        seatInventory: {},
        editingBusId: null,
        safetySeats: [],
    };

    const charts = {
        dashboardRevenue: null,
        revenueRoutes: null,
        demandForecast: null,
    };

    function toArray(payload, key) {
        if (!payload) return [];
        if (key && Array.isArray(payload[key])) return payload[key];
        if (Array.isArray(payload)) return payload;
        if (Array.isArray(payload.results)) return payload.results;
        return [];
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function formatCurrency(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            maximumFractionDigits: 0,
        }).format(Number(amount) || 0);
    }

    function formatCompactCurrency(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            notation: 'compact',
            maximumFractionDigits: 1,
        }).format(Number(amount) || 0);
    }

    function formatDateTime(value) {
        if (!value) return 'N/A';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return 'N/A';
        return date.toLocaleString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            hour12: true,
        }).replace(/\b(am|pm|AM|PM)\s+(am|pm|AM|PM)\b/i, '$1');
    }

    function formatDate(value) {
        if (!value) return 'N/A';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return 'N/A';
        return date.toLocaleDateString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
        });
    }

    function formatTime(value) {
        if (!value) return 'N/A';
        if (/^\d{2}:\d{2}/.test(String(value))) {
            const parsed = splitBackendTime(value);
            let h = Number(parsed.time.split(':')[0]);
            h = h % 12;
            if (h === 0) h = 12;
            const m = parsed.time.split(':')[1];
            return `${String(h).padStart(2, '0')}:${m} ${parsed.meridiem}`;
        }
        return formatDateTime(value).replace(/\b(am|pm|AM|PM)\s+(am|pm|AM|PM)\b/i, '$1');
    }

    function splitBackendTime(value) {
        const raw = String(value || '').trim();
        const match = raw.match(/^(\d{1,2}):(\d{2})/);
        if (!match) {
            return { time: '', meridiem: 'AM' };
        }

        let hours = Number(match[1]);
        const minutes = match[2];
        const meridiem = hours >= 12 ? 'PM' : 'AM';

        return {
            time: `${String(hours).padStart(2, '0')}:${minutes}`,
            meridiem,
        };
    }

    function toBackendTime(timeValue, meridiemValue) {
        let raw = String(timeValue || '').trim();
        if (!raw) return '';

        let meridiem = String(meridiemValue || '').trim().toUpperCase();
        const amPmMatch = raw.match(/\s*(AM|PM)\s*$/i);
        if (amPmMatch) {
            meridiem = amPmMatch[1].toUpperCase();
            raw = raw.replace(/\s*(AM|PM)\s*$/i, '');
        }

        const match = raw.match(/^(\d{1,2}):(\d{2})(:(\d{2}))?$/);
        if (!match) return '';

        let hours = Number(match[1]);
        const minutes = String(match[2]).padStart(2, '0');
        const seconds = match[4] ? String(match[4]).padStart(2, '0') : '00';

        if (meridiem === 'PM' && hours < 12) {
            hours += 12;
        } else if (meridiem === 'AM' && hours === 12) {
            hours = 0;
        }

        return `${String(hours).padStart(2, '0')}:${minutes}:${seconds}`;
    }

    function formatRoute(route) {
        if (!route) return 'N/A';
        return `${route.source || 'Unknown'} -> ${route.destination || 'Unknown'}`;
    }

    function statusBadgeClass(status) {
        const normalized = String(status || '').toLowerCase();
        if (normalized === 'confirmed' || normalized === 'reached' || normalized === 'completed' || normalized === 'paid' || normalized === 'active') return 'success';
        if (normalized === 'cancelled' || normalized === 'failed' || normalized === 'skipped') return 'danger';
        if (normalized === 'high' || normalized === 'very_high' || normalized === 'very high' || normalized === 'delayed') return 'warning';
        return 'info';
    }

    function getBusImageByTitle(title) {
        if (!title) return '/static/images/bus2.png';
        let hash = 0;
        for (let i = 0; i < title.length; i++) {
            hash = title.charCodeAt(i) + ((hash << 5) - hash);
        }
        const index = Math.abs(hash % 3) + 1;
        return `/static/images/bus${index}.png`;
    }

    function showMessage(message, type) {
        if (typeof window.showAlert === 'function') {
            window.showAlert(message, type || 'info');
            return;
        }
        window.alert(message);
    }

    function setText(id, value) {
        const element = document.getElementById(id);
        if (element) element.textContent = value;
    }

    function setHTML(id, value) {
        const element = document.getElementById(id);
        if (element) element.innerHTML = value;
    }

    function getBusById(busId) {
        return state.buses.find((bus) => String(bus.id) === String(busId)) || null;
    }

    function normalizeRouteValue(value) {
        return String(value || '')
            .trim()
            .toLowerCase()
            .replace(/\s+/g, ' ');
    }

    function findRouteByManualInput(source, destination) {
        const normalizedSource = normalizeRouteValue(source);
        const normalizedDestination = normalizeRouteValue(destination);
        if (!normalizedSource || !normalizedDestination) return null;
        return state.routes.find((route) => (
            normalizeRouteValue(route.source) === normalizedSource
            && normalizeRouteValue(route.destination) === normalizedDestination
        )) || null;
    }

    function setBusNewRouteFieldsVisibility(visible) {
        const panel = document.getElementById('ownerBusNewRouteFields');
        if (panel) {
            panel.hidden = !visible;
            panel.querySelectorAll('input, select, textarea').forEach((field) => {
                field.disabled = !visible;
            });
        }
    }

    function setBusRouteTimeFields(timeInputId, meridiemInputId, value) {
        const timeInput = document.getElementById(timeInputId);
        const meridiemInput = document.getElementById(meridiemInputId);
        const parsedTime = splitBackendTime(value);
        if (timeInput) timeInput.value = parsedTime.time;
        if (meridiemInput) meridiemInput.value = parsedTime.meridiem;
    }

    function fillBusNewRouteFields(route) {
        const distanceInput = document.getElementById('ownerBusRouteDistance');
        const durationInput = document.getElementById('ownerBusRouteDuration');
        const frequencyInput = document.getElementById('ownerBusRouteFrequency');
        const descriptionInput = document.getElementById('ownerBusRouteDescription');

        if (distanceInput) distanceInput.value = route?.distance || '';
        if (durationInput) durationInput.value = route?.duration || '';
        if (frequencyInput) frequencyInput.value = route?.frequency || 'Daily';
        if (descriptionInput) descriptionInput.value = route?.description || '';
        setBusRouteTimeFields('ownerBusRouteDepartureTime', 'ownerBusRouteDepartureMeridiem', route?.departure_time);
        setBusRouteTimeFields('ownerBusRouteArrivalTime', 'ownerBusRouteArrivalMeridiem', route?.arrival_time);
    }

    function resetBusNewRouteFields() {
        const distanceInput = document.getElementById('ownerBusRouteDistance');
        const durationInput = document.getElementById('ownerBusRouteDuration');
        const frequencyInput = document.getElementById('ownerBusRouteFrequency');
        const descriptionInput = document.getElementById('ownerBusRouteDescription');
        const departureTimeInput = document.getElementById('ownerBusRouteDepartureTime');
        const departureMeridiemInput = document.getElementById('ownerBusRouteDepartureMeridiem');
        const arrivalTimeInput = document.getElementById('ownerBusRouteArrivalTime');
        const arrivalMeridiemInput = document.getElementById('ownerBusRouteArrivalMeridiem');

        if (distanceInput) distanceInput.value = '';
        if (durationInput) durationInput.value = '';
        if (frequencyInput) frequencyInput.value = 'Daily';
        if (descriptionInput) descriptionInput.value = '';
        if (departureTimeInput) departureTimeInput.value = '';
        if (departureMeridiemInput) departureMeridiemInput.value = 'AM';
        if (arrivalTimeInput) arrivalTimeInput.value = '';
        if (arrivalMeridiemInput) arrivalMeridiemInput.value = 'AM';
    }

    function updateBusNewRouteFieldsVisibility(matchedRoute = null) {
        const routeSelect = document.getElementById('ownerBusRoute');
        const fromValue = document.getElementById('ownerBusRouteFrom')?.value;
        const toValue = document.getElementById('ownerBusRouteTo')?.value;
        const manualSource = normalizeRouteValue(fromValue);
        const manualDestination = normalizeRouteValue(toValue);
        const shouldShow = !routeSelect?.value && !matchedRoute && manualSource && manualDestination;
        setBusNewRouteFieldsVisibility(Boolean(shouldShow));
        return Boolean(shouldShow);
    }

    function upsertRouteIntoState(route) {
        if (!route?.id) return;
        const nextRoutes = state.routes.filter((item) => String(item.id) !== String(route.id));
        nextRoutes.push(route);
        nextRoutes.sort((left, right) => formatRoute(left).localeCompare(formatRoute(right), undefined, { sensitivity: 'base' }));
        state.routes = nextRoutes;
    }

    function syncManualRouteFieldsFromSelection() {
        const routeId = document.getElementById('ownerBusRoute')?.value;
        const route = state.routes.find((item) => String(item.id) === String(routeId));
        if (!route) {
            updateBusNewRouteFieldsVisibility(syncRouteSelectionFromManualFields());
            return null;
        }
        const fromInput = document.getElementById('ownerBusRouteFrom');
        const toInput = document.getElementById('ownerBusRouteTo');
        const chargeInput = document.getElementById('ownerBusCharge');
        if (fromInput) fromInput.value = route.source || '';
        if (toInput) toInput.value = route.destination || '';
        if (chargeInput && !chargeInput.value && route.base_fare) {
            chargeInput.value = route.base_fare;
        }
        fillBusNewRouteFields(route);
        updateBusNewRouteFieldsVisibility(route);
        return route;
    }

    function syncRouteSelectionFromManualFields() {
        const fromValue = document.getElementById('ownerBusRouteFrom')?.value;
        const toValue = document.getElementById('ownerBusRouteTo')?.value;
        const matchedRoute = findRouteByManualInput(fromValue, toValue);
        const routeSelect = document.getElementById('ownerBusRoute');
        const chargeInput = document.getElementById('ownerBusCharge');
        if (routeSelect) {
            routeSelect.value = matchedRoute ? matchedRoute.id : '';
        }
        if (matchedRoute && chargeInput && !chargeInput.value && matchedRoute.base_fare) {
            chargeInput.value = matchedRoute.base_fare;
        }
        updateBusNewRouteFieldsVisibility(matchedRoute);
        return matchedRoute;
    }

    async function loadStats() {
        state.stats = await api.getOwnerStats();
        return state.stats;
    }

    async function loadBuses() {
        state.buses = toArray(await api.getOwnerBuses());
        return state.buses;
    }

    async function loadRoutes() {
        state.routes = toArray(await api.request('/routes/'));
        return state.routes;
    }

    async function loadPlaceOptions() {
        try {
            const payload = await api.getPlaceOptions();
            state.placeOptions = toArray(payload, 'places');
        } catch (error) {
            state.placeOptions = [];
        }
        return state.placeOptions;
    }

    async function loadBookings() {
        const payload = await api.getOwnerBookings();
        state.bookings = toArray(payload, 'bookings');
        return state.bookings;
    }

    async function loadUpcomingTrips() {
        const payload = await api.getOwnerUpcomingTrips();
        state.upcomingTrips = toArray(payload, 'upcoming_trips');
        return state.upcomingTrips;
    }

    async function loadDemandForecast() {
        state.demandForecast = await api.getOwnerDemandForecast({ days: 7 });
        return state.demandForecast;
    }

    async function loadNotifications() {
        const payload = await api.getNotifications();
        state.notifications = toArray(payload, 'notifications');
        updateNotificationBadges(payload?.unread_count || 0);
        return state.notifications;
    }

    function updateNotificationBadges(unreadCount) {
        setText('ownerSidebarNotificationBadge', unreadCount);
        setText('ownerHeaderNotificationBadge', unreadCount);
    }

    function renderAmenityChecklist(containerId, selectedAmenities) {
        const selected = new Set((selectedAmenities || []).map((item) => String(item).toLowerCase()));
        setHTML(
            containerId,
            amenityOptions.map((item) => `
                <label class="owner-checkbox">
                    <input type="checkbox" value="${item.value}" ${selected.has(item.value.toLowerCase()) ? 'checked' : ''}>
                    <span>${item.label}</span>
                </label>
            `).join('')
        );
    }

    function getSelectedAmenities(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return [];
        return Array.from(container.querySelectorAll('input[type="checkbox"]:checked')).map((input) => input.value);
    }

    function decorateProfileAvatar() {
        const avatar = document.getElementById('ownerProfileAvatar');
        if (!avatar) return;
        const name = document.body.dataset.profileName || 'Bus Operator';
        const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]?.toUpperCase() || '').join('');
        avatar.textContent = initials || 'BO';
    }

    function bindLogout() {
        const link = document.getElementById('ownerLogoutLink');
        if (!link) return;
        link.addEventListener('click', async (event) => {
            event.preventDefault();
            try {
                await api.logout();
            } catch (error) {
                console.warn('Logout warning:', error);
            } finally {
                window.location.href = link.getAttribute('href');
            }
        });
    }

    function getConfirmedBookings(bookings) {
        return (bookings || []).filter((booking) => String(booking.booking_status || '').toLowerCase() === 'confirmed');
    }

    function aggregateRevenueByDay(bookings, days) {
        const confirmed = getConfirmedBookings(bookings);
        const today = new Date();
        const labels = [];
        const values = [];
        for (let index = days - 1; index >= 0; index -= 1) {
            const current = new Date(today);
            current.setDate(today.getDate() - index);
            const key = current.toDateString();
            labels.push(current.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }));
            const revenue = confirmed
                .filter((booking) => booking.booking_time && new Date(booking.booking_time).toDateString() === key)
                .reduce((sum, booking) => sum + Number(booking.final_price || 0), 0);
            values.push(Number(revenue.toFixed(2)));
        }
        return { labels, values };
    }

    function aggregateRevenueByRoute(bookings) {
        const routeMap = {};
        getConfirmedBookings(bookings).forEach((booking) => {
            const route = formatRoute(booking?.schedule?.bus?.route);
            if (!routeMap[route]) {
                routeMap[route] = { bookings: 0, baseFare: 0, finalRevenue: 0 };
            }
            routeMap[route].bookings += 1;
            routeMap[route].baseFare += Number(booking.base_fare || 0);
            routeMap[route].finalRevenue += Number(booking.final_price || 0);
        });
        return Object.entries(routeMap)
            .map(([route, values]) => ({
                route,
                bookings: values.bookings,
                baseFare: values.baseFare,
                finalRevenue: values.finalRevenue,
                lift: values.baseFare > 0 ? ((values.finalRevenue - values.baseFare) / values.baseFare) * 100 : 0,
            }))
            .sort((left, right) => right.finalRevenue - left.finalRevenue);
    }

    function buildRevenueChartLabel(routeLabel) {
        const [source, destination] = String(routeLabel || '').split(' -> ');
        if (source && destination) {
            return [source, destination];
        }
        return [String(routeLabel || 'Unknown route')];
    }

    function destroyChart(chartKey) {
        if (charts[chartKey]) {
            charts[chartKey].destroy();
            charts[chartKey] = null;
        }
    }

    function renderDashboardStats() {
        const stats = state.stats || {};
        const highDemandCount = (state.upcomingTrips || []).filter((trip) => ['high', 'very_high', 'very high'].includes(String(trip.demand_level || '').toLowerCase())).length;
        setText('ownerStatBuses', stats.total_buses || 0);
        setText('ownerStatRoutes', stats.active_routes || 0);
        setText('ownerStatBookings', stats.today_bookings || 0);
        setText('ownerStatRevenue', formatCurrency(stats.monthly_revenue || 0));
        setText('ownerStatUpcomingTrips', (state.upcomingTrips || []).length);
        setText('ownerStatOccupancy', `${Number(stats.avg_occupancy || 0).toFixed(1)}%`);
        setText('ownerStatHighDemand', highDemandCount);
    }

    function renderDashboardRevenueChart() {
        const canvas = document.getElementById('ownerDashboardRevenueChart');
        if (!canvas || typeof Chart === 'undefined') return;
        destroyChart('dashboardRevenue');
        const series = aggregateRevenueByDay(state.bookings, 7);
        charts.dashboardRevenue = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels: series.labels,
                datasets: [{
                    label: 'Revenue',
                    data: series.values,
                    borderColor: 'hsl(355, 70%, 58%)',
                    backgroundColor: 'hsla(355, 70%, 58%, 0.1)',
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: 'hsl(355, 70%, 58%)',
                    pointBorderColor: '#fff',
                    pointHoverRadius: 6,
                    borderWidth: 3
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { 
                    legend: { display: false } ,
                    tooltip: {
                        backgroundColor: 'hsl(220, 74%, 15%)',
                        padding: 12,
                        titleFont: { size: 14, weight: 'bold' },
                        bodyFont: { size: 13 },
                        cornerRadius: 10
                    }
                },
                scales: {
                    x: { grid: { display: false } },
                    y: { 
                        beginAtZero: true,
                        grid: { color: 'rgba(0,0,0,0.05)' }
                    }
                }
            },
        });
    }

    function renderDashboardTables() {
        const upcomingTrips = (state.upcomingTrips || []).slice(0, 5);
        setHTML(
            'ownerDashboardUpcomingBody',
            upcomingTrips.length
                ? upcomingTrips.map((trip) => {
                    const busImage = getBusImageByTitle(trip.bus_number);
                    return `
                        <tr>
                            <td>
                                <div style="display: flex; gap: 12px; align-items: center;">
                                    <img src="${busImage}" style="width: 44px; height: 32px; border-radius: 6px; object-fit: cover; box-shadow: 0 4px 10px rgba(0,0,0,0.1);" alt="Bus">
                                    <span>${escapeHtml(trip.bus_number)}</span>
                                </div>
                            </td>
                            <td>${escapeHtml(formatRoute(trip.route))}</td>
                            <td>${escapeHtml(formatDateTime(trip.route?.departure_time))}</td>
                            <td>${trip.available_seats}/${trip.total_seats}</td>
                            <td><span class="owner-pill ${statusBadgeClass(trip.demand_level)}">${escapeHtml(String(trip.demand_level || 'medium').replace(/_/g, ' '))}</span></td>
                        </tr>
                    `;
                }).join('')
                : '<tr><td colspan="5" class="owner-empty-state">No upcoming trips scheduled yet.</td></tr>'
        );

        const bookings = (state.bookings || []).slice(0, 5);
        setHTML(
            'ownerDashboardRecentBookingsBody',
            bookings.length
                ? bookings.map((booking) => `
                    <tr>
                        <td>${escapeHtml(booking.passenger_name || 'Passenger')}</td>
                        <td>${escapeHtml(formatRoute(booking?.schedule?.bus?.route))}</td>
                        <td>${escapeHtml(Array.isArray(booking.seat_numbers) ? booking.seat_numbers.join(', ') : booking.seat_numbers || 'N/A')}</td>
                        <td><span class="owner-pill ${statusBadgeClass(booking.booking_status)}">${escapeHtml(booking.booking_status || 'pending')}</span></td>
                    </tr>
                `).join('')
                : '<tr><td colspan="4" class="owner-empty-state">No recent bookings found.</td></tr>'
        );
    }

    function renderDashboardDemandAlerts() {
        const container = document.getElementById('ownerDashboardDemandAlerts');
        if (!container) return;
        const routes = toArray(state.demandForecast, 'routes').slice(0, 4);
        container.innerHTML = routes.length
            ? routes.map((route) => `
                <div class="owner-insight-item" style="border-left: 4px solid var(--owner-primary); position: relative; overflow: hidden;">
                    <i class="fas fa-brain" style="position: absolute; right: -10px; top: -10px; font-size: 4rem; opacity: 0.05; transform: rotate(-15deg);"></i>
                    <h4 style="display: flex; align-items: center; gap: 8px;"><i class="fas fa-microchip" style="color: var(--owner-primary); font-size: 0.8rem;"></i> ${escapeHtml(route.route_label)}</h4>
                    <div class="owner-card-subtitle" style="margin-top: 10px;">Peak occupancy expected on:</div>
                    <div style="margin-top: 6px; display: flex; flex-wrap: wrap; gap: 6px;">
                        ${(route.peak_travel_dates || []).map((d) => `<span class="owner-pill info" style="font-size: 0.7rem;">${formatDate(d)}</span>`).join('')}
                    </div>
                    <div class="owner-card-subtitle" style="margin-top: 12px; font-weight: 700; color: var(--owner-secondary);">
                        AI Recommendation: <span style="color: var(--owner-success);">Deploy ${route.suggested_extra_buses || 0} extra buses</span>
                    </div>
                </div>
            `).join('')
            : '<div class="owner-empty-state"><i class="fas fa-brain"></i>No demand forecast available for your active routes yet.</div>';
    }

    function populateBusAndRouteOptions() {
        ['ownerBusRoute'].map((id) => document.getElementById(id)).filter(Boolean).forEach((select) => {
            select.innerHTML = '<option value="">Select route (optional)</option>' + state.routes.map((route) => `<option value="${route.id}">${escapeHtml(formatRoute(route))}</option>`).join('');
        });

        const fallbackPlaces = state.routes.flatMap((route) => [route?.source, route?.destination]);
        const placeOptions = [...new Set((state.placeOptions.length ? state.placeOptions : fallbackPlaces)
            .map((place) => String(place || '').trim())
            .filter(Boolean))]
            .sort((left, right) => left.localeCompare(right, undefined, { sensitivity: 'base' }));
        const fromDatalist = document.getElementById('ownerBusRouteFromOptions');
        const toDatalist = document.getElementById('ownerBusRouteToOptions');
        if (fromDatalist) {
            fromDatalist.innerHTML = placeOptions
                .map((city) => `<option value="${escapeHtml(city)}"></option>`)
                .join('');
        }
        if (toDatalist) {
            toDatalist.innerHTML = placeOptions
                .map((city) => `<option value="${escapeHtml(city)}"></option>`)
                .join('');
        }

        ['ownerSeatBuilderBus', 'ownerAddStopsBus', 'ownerStopStatusBus', 'ownerAmenitiesBus', 'ownerSafetyBus']
            .map((id) => document.getElementById(id))
            .filter(Boolean)
            .forEach((select) => {
                const label = select.id === 'ownerSeatBuilderBus' ? 'Choose bus' : 'Select bus';
                select.innerHTML = `<option value="">${label}</option>` + state.buses.map((bus) => `<option value="${bus.id}">${escapeHtml(bus.bus_number)} - ${escapeHtml(formatRoute(bus.route))}</option>`).join('');
            });
    }

    function renderBusTable() {
        const body = document.getElementById('ownerBusTableBody');
        if (!body) return;
        body.innerHTML = state.buses.length
            ? state.buses.map((bus) => {
                const busImage = getBusImageByTitle(bus.bus_number);
                return `
                    <tr>
                        <td>
                            <div style="display: flex; gap: 12px; align-items: center;">
                                <img src="${busImage}" style="width: 50px; height: 36px; border-radius: 6px; object-fit: cover; box-shadow: 0 4px 10px rgba(0,0,0,0.1);" alt="Bus">
                                <strong>${escapeHtml(bus.bus_number)}</strong>
                            </div>
                        </td>
                        <td>${escapeHtml(formatRoute(bus.route))}</td>
                        <td>${escapeHtml(bus.bus_type || 'N/A')}</td>
                        <td>${Number(bus.total_seats || 0)}</td>
                        <td>${formatCurrency(bus.per_person_charge ?? bus.route?.base_fare ?? 0)}</td>
                        <td>${escapeHtml((bus.amenities || []).join(', ') || 'None')}</td>
                        <td><button class="owner-btn ghost" type="button" data-edit-bus="${bus.id}">Edit</button></td>
                    </tr>
                `;
            }).join('')
            : '<tr><td colspan="7" class="owner-empty-state">No buses registered yet.</td></tr>';
    }

    function resetBusForm() {
        state.editingBusId = null;
        document.getElementById('ownerBusForm')?.reset();
        renderAmenityChecklist('ownerBusAmenityChecklist', []);
        const fromInput = document.getElementById('ownerBusRouteFrom');
        const toInput = document.getElementById('ownerBusRouteTo');
        const chargeInput = document.getElementById('ownerBusCharge');
        if (fromInput) fromInput.value = '';
        if (toInput) toInput.value = '';
        if (chargeInput) chargeInput.value = '';
        resetBusNewRouteFields();
        setBusNewRouteFieldsVisibility(false);
        const button = document.getElementById('ownerBusSaveButton');
        if (button) button.innerHTML = '<i class="fas fa-save"></i>Save bus';
    }

    function fillBusForm(busId) {
        const bus = getBusById(busId);
        if (!bus) return;
        state.editingBusId = String(bus.id);
        document.getElementById('ownerBusNumber').value = bus.bus_number || '';
        document.getElementById('ownerBusType').value = bus.bus_type || '';
        document.getElementById('ownerBusSeats').value = bus.total_seats || '';
        document.getElementById('ownerBusRoute').value = bus.route?.id || '';
        document.getElementById('ownerBusRouteFrom').value = bus.route?.source || '';
        document.getElementById('ownerBusRouteTo').value = bus.route?.destination || '';
        document.getElementById('ownerBusCharge').value = bus.per_person_charge || bus.route?.base_fare || '';
        document.getElementById('ownerBusComfort').value = bus.comfort_level || 1;
        fillBusNewRouteFields(bus.route);
        setBusNewRouteFieldsVisibility(false);
        renderAmenityChecklist('ownerBusAmenityChecklist', bus.amenities || []);
        const button = document.getElementById('ownerBusSaveButton');
        if (button) button.innerHTML = '<i class="fas fa-save"></i>Update bus';
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    async function resolveBusRouteId() {
        const selectedRouteId = document.getElementById('ownerBusRoute')?.value;
        if (selectedRouteId) {
            return selectedRouteId;
        }

        const source = document.getElementById('ownerBusRouteFrom')?.value.trim();
        const destination = document.getElementById('ownerBusRouteTo')?.value.trim();
        const matchedRoute = syncRouteSelectionFromManualFields();
        if (matchedRoute?.id) {
            return matchedRoute.id;
        }
        if (!source || !destination) {
            return '';
        }
        if (normalizeRouteValue(source) === normalizeRouteValue(destination)) {
            throw new Error('From and To cannot be the same city.');
        }

        const perPersonCharge = document.getElementById('ownerBusCharge')?.value?.trim();
        const distance = document.getElementById('ownerBusRouteDistance')?.value?.trim();
        const duration = document.getElementById('ownerBusRouteDuration')?.value?.trim();
        if (!perPersonCharge) {
            throw new Error('Enter the bus charge per person before creating a new route.');
        }
        if (!distance || !duration) {
            throw new Error('Enter distance and duration to create a new route from this page.');
        }

        const departureRaw = document.getElementById('ownerBusRouteDepartureTime')?.value;
        const arrivalRaw = document.getElementById('ownerBusRouteArrivalTime')?.value;

        if (!departureRaw || !arrivalRaw) {
            throw new Error('Departure and arrival times are required for creating a new route.');
        }
        const departureTime = departureRaw
            ? toBackendTime(departureRaw, document.getElementById('ownerBusRouteDepartureMeridiem')?.value)
            : '';
        const arrivalTime = arrivalRaw
            ? toBackendTime(arrivalRaw, document.getElementById('ownerBusRouteArrivalMeridiem')?.value)
            : '';
        if (departureRaw && !departureTime) {
            throw new Error('Please select a valid departure time with AM or PM for the new route.');
        }
        if (arrivalRaw && !arrivalTime) {
            throw new Error('Please select a valid arrival time with AM or PM for the new route.');
        }

        const routePayload = {
            source,
            destination,
            distance,
            duration,
            base_fare: perPersonCharge,
            frequency: document.getElementById('ownerBusRouteFrequency')?.value?.trim() || 'Daily',
            description: document.getElementById('ownerBusRouteDescription')?.value?.trim() || '',
            is_active: true,
        };
        if (departureTime) {
            routePayload.departure_time = departureTime;
        }
        if (arrivalTime) {
            routePayload.arrival_time = arrivalTime;
        }

        try {
            const createdRoute = await api.createRoute(routePayload);
            upsertRouteIntoState(createdRoute);
            populateBusAndRouteOptions();
            const routeSelect = document.getElementById('ownerBusRoute');
            if (routeSelect) routeSelect.value = createdRoute.id;
            showMessage(`New route ${source} -> ${destination} created successfully.`, 'success');
            return createdRoute.id;
        } catch (error) {
            await loadRoutes();
            const existingRoute = findRouteByManualInput(source, destination);
            if (existingRoute?.id) {
                populateBusAndRouteOptions();
                const routeSelect = document.getElementById('ownerBusRoute');
                if (routeSelect) routeSelect.value = existingRoute.id;
                return existingRoute.id;
            }
            throw error;
        }
    }

    async function saveBusForm(event) {
        event.preventDefault();
        const busNumber = document.getElementById('ownerBusNumber').value.trim();
        const busType = document.getElementById('ownerBusType').value;
        const totalSeats = document.getElementById('ownerBusSeats').value;
        const perPersonCharge = document.getElementById('ownerBusCharge').value;
        const comfortLevel = document.getElementById('ownerBusComfort').value || 1;
        const amenities = getSelectedAmenities('ownerBusAmenityChecklist');
        if (!busNumber || !busType || !totalSeats) {
            showMessage('Please complete all required bus fields.', 'warning');
            return;
        }

        try {
            const routeId = await resolveBusRouteId();
            if (!routeId) {
                showMessage('Select an assigned route, or enter From and To to link or create a route.', 'warning');
                return;
            }

            const formData = new FormData();
            formData.append('busNumber', busNumber);
            formData.append('busType', busType);
            formData.append('totalSeats', totalSeats);
            formData.append('route_id', routeId);
            if (perPersonCharge) formData.append('perPersonCharge', perPersonCharge);
            formData.append('comfortLevel', comfortLevel);
            formData.append('amenities', amenities.join(', '));
            const imageFile = document.getElementById('ownerBusImage')?.files?.[0];
            if (imageFile) formData.append('image', imageFile);

            if (state.editingBusId) {
                await api.updateBus(state.editingBusId, formData);
                showMessage('Bus details updated successfully.', 'success');
            } else {
                await api.createBus(formData);
                showMessage('Bus created successfully.', 'success');
            }
            resetBusForm();
            await loadBuses();
            populateBusAndRouteOptions();
            renderBusTable();
        } catch (error) {
            showMessage(error.message || 'Unable to save bus details.', 'danger');
        }
    }

    function buildStandardSeatLayout(bus) {
        const totalSeats = Number(bus?.total_seats || 0);
        const letters = ['A', 'B', 'C', 'D'];
        const seats = [];
        for (let index = 0; index < totalSeats; index += 1) {
            const row = Math.floor(index / 4) + 1;
            const column = (index % 4) + 1;
            const seatNumber = `${row}${letters[index % 4]}`;
            seats.push({
                seat_number: seatNumber,
                seat_label: seatNumber,
                row_number: row,
                column_number: column,
                is_window: column === 1 || column === 4,
                is_aisle: column === 2 || column === 3,
                seat_type: 'standard',
                deck: 'single',
                price_multiplier: 1,
                is_active: true,
            });
        }
        return seats;
    }

    async function previewSeatInventory(busId) {
        const preview = document.getElementById('ownerSeatLayoutPreview');
        if (!preview || !busId) return;
        preview.innerHTML = '<div class="owner-loading-state"><i class="fas fa-spinner fa-spin"></i>Loading seat inventory...</div>';
        try {
            const payload = await api.getSeatAvailability(busId);
            state.seatInventory[busId] = payload;
            const seats = toArray(payload, 'seats');
            preview.innerHTML = seats.length
                ? `
                    <div class="owner-seat-card">
                        <h4>${escapeHtml(payload.bus?.bus_number || 'Bus')} seat layout</h4>
                        <div class="owner-mini-meta">
                            <span>Configured seats: ${payload.configured_seats || 0}</span>
                            <span>Available seats: ${payload.available_seats || 0}</span>
                            <span>Booked seats: ${payload.booked_seats || 0}</span>
                        </div>
                        <div class="owner-button-row" style="margin-top:14px;">${seats.slice(0, 24).map((seat) => `<span class="owner-seat-chip ${seat.is_pink_seat ? 'pink' : ''} ${seat.is_window ? 'window' : ''}">${escapeHtml(seat.seat_number)}</span>`).join('')}</div>
                    </div>
                `
                : '<div class="owner-empty-state"><i class="fas fa-chair"></i>No configured seats found for this bus.</div>';
        } catch (error) {
            preview.innerHTML = '<div class="owner-empty-state"><i class="fas fa-triangle-exclamation"></i>Unable to load seat inventory for this bus.</div>';
        }
    }

    async function generateSeatLayout() {
        const busId = document.getElementById('ownerSeatBuilderBus')?.value;
        if (!busId) {
            showMessage('Select a bus before generating the seat layout.', 'warning');
            return;
        }
        const bus = getBusById(busId);
        if (!bus) return;
        try {
            await api.updateSeatAvailability(busId, {
                seats: buildStandardSeatLayout(bus),
                sync_total_seats: true,
                deactivate_missing: true,
            });
            showMessage('Standard seat layout generated successfully.', 'success');
            await previewSeatInventory(busId);
        } catch (error) {
            showMessage(error.message || 'Unable to generate seat layout.', 'danger');
        }
    }

    function renderRouteTable() {
        const body = document.getElementById('ownerRouteTableBody');
        if (!body) return;
        const busCountByRoute = {};
        state.buses.forEach((bus) => {
            const routeId = bus.route?.id;
            if (!routeId) return;
            busCountByRoute[routeId] = (busCountByRoute[routeId] || 0) + 1;
        });
        body.innerHTML = state.routes.length
            ? state.routes.map((route) => `
                <tr>
                    <td>${escapeHtml(formatRoute(route))}</td>
                    <td>${Number(route.distance || 0)} km</td>
                    <td>${Number(route.duration || 0)} hrs</td>
                    <td>${escapeHtml(formatTime(route.departure_time))}</td>
                    <td>${formatCurrency(route.base_fare || 0)}</td>
                    <td>${busCountByRoute[route.id] || 0}</td>
                </tr>
            `).join('')
            : '<tr><td colspan="6" class="owner-empty-state">No routes configured yet.</td></tr>';
    }

    async function saveRouteForm(event) {
        event.preventDefault();
        const source = document.getElementById('ownerRouteSource').value.trim();
        const destination = document.getElementById('ownerRouteDestination').value.trim();
        const distance = document.getElementById('ownerRouteDistance').value;
        const duration = document.getElementById('ownerRouteDuration').value;
        const baseFare = document.getElementById('ownerRouteBaseFare').value;
        const departureTime = toBackendTime(
            document.getElementById('ownerRouteDepartureTime').value,
            document.getElementById('ownerRouteDepartureMeridiem')?.value
        );
        const arrivalTime = toBackendTime(
            document.getElementById('ownerRouteArrivalTime').value,
            document.getElementById('ownerRouteArrivalMeridiem')?.value
        );

        if (!departureTime || !arrivalTime) {
            showMessage('Please select valid route times with AM or PM.', 'warning');
            return;
        }

        if (!source || !destination || !distance || !duration || !baseFare) {
            showMessage('Please complete all required route fields.', 'warning');
            return;
        }

        if (normalizeRouteValue(source) === normalizeRouteValue(destination)) {
            showMessage('Source and destination cannot be the same city.', 'warning');
            return;
        }

        try {
            await api.createRoute({
                source,
                destination,
                distance,
                duration,
                base_fare: baseFare,
                frequency: document.getElementById('ownerRouteFrequency').value.trim() || 'Daily',
                departure_time: departureTime,
                arrival_time: arrivalTime,
                description: document.getElementById('ownerRouteDescription').value.trim(),
                is_active: true,
            });
            document.getElementById('ownerRouteForm').reset();
            if (document.getElementById('ownerRouteDepartureMeridiem')) {
                document.getElementById('ownerRouteDepartureMeridiem').value = 'AM';
            }
            if (document.getElementById('ownerRouteArrivalMeridiem')) {
                document.getElementById('ownerRouteArrivalMeridiem').value = 'AM';
            }
            showMessage('Route saved successfully.', 'success');
            await loadRoutes();
            renderRouteTable();
            populateBusAndRouteOptions();
        } catch (error) {
            const message = String(error.message || '');
            if (message.toLowerCase().includes('unique') || message.toLowerCase().includes('already exists')) {
                showMessage('This route already exists for your operator account.', 'warning');
                await loadRoutes();
                renderRouteTable();
                populateBusAndRouteOptions();
                return;
            }
            showMessage(message || 'Unable to save route.', 'danger');
        }
    }

    function createStopRow(stop) {
        const stopTime = splitBackendTime(stop?.expected_reaching_time);
        return `
            <tr>
                <td><input type="hidden" data-stop-id value="${escapeHtml(stop?.id || '')}"><input class="owner-input" data-stop-name type="text" value="${escapeHtml(stop?.name || '')}" placeholder="Stop name"></td>
                <td>
                    <div class="owner-time-field">
                        <input class="owner-input" data-stop-time type="time" value="${escapeHtml(stopTime.time)}">
                    </div>
                </td>
                <td><input class="owner-input" data-stop-distance type="number" min="0" step="0.1" value="${escapeHtml(stop?.distance_from_source || '')}" placeholder="KM"></td>
                <td><span class="owner-pill ${statusBadgeClass(stop?.status || 'scheduled')}">${escapeHtml(stop?.status || 'scheduled')}</span></td>
                <td><button class="owner-btn ghost" type="button" data-remove-stop-row>Remove</button></td>
            </tr>
        `;
    }

    async function loadStopsForBus(busId, tableBodyId, routeSelectId, enableStatusUpdates) {
        const tbody = document.getElementById(tableBodyId);
        const routeSelect = routeSelectId ? document.getElementById(routeSelectId) : null;
        if (!tbody) return;
        if (!busId) {
            tbody.innerHTML = `<tr><td colspan="${enableStatusUpdates ? 4 : 5}" class="owner-empty-state">Select a bus to continue.</td></tr>`;
            if (routeSelect) routeSelect.innerHTML = '<option value="">Route auto-selected from bus</option>';
            return;
        }
        const bus = getBusById(busId);
        if (routeSelect && bus?.route) {
            routeSelect.innerHTML = `<option value="${bus.route.id}">${escapeHtml(formatRoute(bus.route))}</option>`;
        }
        try {
            const payload = await api.getOwnerStops(busId);
            const stops = toArray(payload, 'stops');
            if (enableStatusUpdates) {
                tbody.innerHTML = stops.length
                    ? stops.map((stop) => `
                        <tr>
                            <td>${escapeHtml(stop.name || 'Stop')}</td>
                            <td>${escapeHtml(formatTime(stop.expected_reaching_time))}</td>
                            <td><span class="owner-pill ${statusBadgeClass(stop.status)}">${escapeHtml(stop.status || 'scheduled')}</span></td>
                            <td>
                                <div class="owner-inline-actions">
                                    <button class="owner-btn ghost" type="button" data-stop-update="${stop.id}" data-stop-state="scheduled">Scheduled</button>
                                    <button class="owner-btn success" type="button" data-stop-update="${stop.id}" data-stop-state="reached">Reached</button>
                                    <button class="owner-btn warning" type="button" data-stop-update="${stop.id}" data-stop-state="delayed">Delayed</button>
                                    <button class="owner-btn danger" type="button" data-stop-update="${stop.id}" data-stop-state="skipped">Skipped</button>
                                </div>
                            </td>
                        </tr>
                    `).join('')
                    : '<tr><td colspan="4" class="owner-empty-state">No stops configured for this bus yet.</td></tr>';
            } else {
                tbody.innerHTML = stops.length ? stops.map((stop) => createStopRow(stop)).join('') : createStopRow({});
            }
        } catch (error) {
            tbody.innerHTML = `<tr><td colspan="${enableStatusUpdates ? 4 : 5}" class="owner-empty-state">Unable to load stops for the selected bus.</td></tr>`;
        }
    }

    async function saveStops() {
        const busId = document.getElementById('ownerAddStopsBus')?.value;
        const routeId = document.getElementById('ownerAddStopsRoute')?.value;
        const tbody = document.getElementById('ownerAddStopsBody');
        if (!busId || !routeId || !tbody) {
            showMessage('Select a bus and route before saving stops.', 'warning');
            return;
        }
        const rows = Array.from(tbody.querySelectorAll('tr'));
        const stops = rows.map((row, index) => ({
            id: row.querySelector('[data-stop-id]')?.value || undefined,
            name: row.querySelector('[data-stop-name]')?.value?.trim(),
            expected_reaching_time: toBackendTime(
                row.querySelector('[data-stop-time]')?.value,
                row.querySelector('[data-stop-meridiem]')?.value
            ) || null,
            distance_from_source: row.querySelector('[data-stop-distance]')?.value || null,
            sequence_order: index + 1,
        })).filter((stop) => stop.name);
        if (!stops.length) {
            showMessage('Add at least one stop before saving.', 'warning');
            return;
        }
        try {
            await api.saveOwnerStops(busId, routeId, stops);
            showMessage('Stops saved successfully.', 'success');
            await loadStopsForBus(busId, 'ownerAddStopsBody', 'ownerAddStopsRoute', false);
        } catch (error) {
            showMessage(error.message || 'Unable to save stops.', 'danger');
        }
    }

    async function updateStopStatus(stopId, nextStatus) {
        try {
            await api.updateStopStatus(stopId, { status: nextStatus });
            showMessage('Stop status updated successfully.', 'success');
            const busId = document.getElementById('ownerStopStatusBus')?.value;
            if (busId) {
                await loadStopsForBus(busId, 'ownerStopStatusBody', null, true);
                await loadNotifications();
            }
        } catch (error) {
            showMessage(error.message || 'Unable to update stop status.', 'danger');
        }
    }

    function renderBookings(bodyId, options) {
        const tbody = document.getElementById(bodyId);
        if (!tbody) return;
        let bookings = [...state.bookings];
        if (options?.status && options.status !== 'all') {
            bookings = bookings.filter((booking) => String(booking.booking_status || '').toLowerCase() === options.status);
        }
        if (!bookings.length) {
            tbody.innerHTML = `<tr><td colspan="${options?.columns || 6}" class="owner-empty-state">No bookings found.</td></tr>`;
            return;
        }

        if (bodyId === 'ownerBookingsBody') {
            tbody.innerHTML = bookings.map((booking) => `
                <tr>
                    <td>${escapeHtml(booking.passenger_name || 'Passenger')}</td>
                    <td>${escapeHtml(formatRoute(booking?.schedule?.bus?.route))}</td>
                    <td>${escapeHtml(formatDateTime(booking?.schedule?.departure_time))}</td>
                    <td>${escapeHtml(Array.isArray(booking.seat_numbers) ? booking.seat_numbers.join(', ') : booking.seat_numbers || 'N/A')}</td>
                    <td>${formatCurrency(booking.final_price || 0)}</td>
                    <td><span class="owner-pill ${statusBadgeClass(booking.booking_status)}">${escapeHtml(booking.booking_status || 'pending')}</span></td>
                </tr>
            `).join('');
            return;
        }

        tbody.innerHTML = bookings.map((booking) => `
            <tr>
                <td>${escapeHtml(booking.booking_reference || String(booking.id).slice(0, 8))}</td>
                <td>${escapeHtml(booking.passenger_name || 'Passenger')}</td>
                <td>${escapeHtml(formatRoute(booking?.schedule?.bus?.route))}</td>
                <td>${escapeHtml(formatDateTime(booking?.schedule?.departure_time))}</td>
                <td><span class="owner-pill ${statusBadgeClass(booking.booking_status)}">${escapeHtml(booking.booking_status || 'pending')}</span></td>
                <td>${formatCurrency(booking.final_price || 0)}</td>
            </tr>
        `).join('');
    }

    function renderUpcomingTripsPage() {
        const trips = state.upcomingTrips || [];
        setText('ownerUpcomingTripsCount', trips.length);
        const avgOccupancy = trips.length ? trips.reduce((sum, trip) => sum + Number(trip.occupancy_rate || 0), 0) / trips.length : 0;
        setText('ownerUpcomingAverageOccupancy', `${avgOccupancy.toFixed(1)}%`);
        const highDemand = trips.filter((trip) => ['high', 'very_high', 'very high'].includes(String(trip.demand_level || '').toLowerCase())).length;
        setText('ownerUpcomingHighDemandCount', highDemand);

        const grid = document.getElementById('ownerUpcomingTripsGrid');
        if (!grid) return;
        grid.innerHTML = trips.length
            ? trips.map((trip) => {
                const occupancy = Number(trip.occupancy_rate || 0);
                const progressClass = occupancy >= 75 ? 'danger' : occupancy >= 45 ? 'warning' : '';
                const busImage = getBusImageByTitle(trip.bus_number);
                return `
                    <article class="owner-trip-card">
                        <div style="display: flex; gap: 16px; margin-bottom: 20px; align-items: flex-start;">
                            <img src="${busImage}" style="width: 100px; height: 70px; border-radius: 12px; object-fit: cover; box-shadow: var(--owner-shadow-sm);" alt="Bus">
                            <div style="flex: 1;">
                                <h4 style="margin: 0;">${escapeHtml(trip.bus_number)}</h4>
                                <div class="owner-card-subtitle">${escapeHtml(formatRoute(trip.route))}</div>
                            </div>
                        </div>
                        <div class="owner-mini-meta">
                            <span><i class="fas fa-clock" style="color: var(--owner-primary);"></i> ${escapeHtml(formatDateTime(trip.route?.departure_time))}</span>
                            <span><i class="fas fa-route" style="color: var(--owner-info);"></i> ${escapeHtml(trip.route?.frequency || 'Daily')}</span>
                            <span><i class="fas fa-ticket" style="color: var(--owner-success);"></i> ${formatCurrency(trip.current_price || 0)}</span>
                        </div>
                        <div class="owner-metric-row"><span>Seats occupancy</span><strong>${trip.available_seats}/${trip.total_seats}</strong></div>
                        <div class="owner-metric-row"><span>Demand status</span><span class="owner-pill ${statusBadgeClass(trip.demand_level)}">${escapeHtml(String(trip.demand_level || 'Medium').replace(/_/g, ' '))}</span></div>
                        <div class="owner-progress ${progressClass}"><span style="width:${occupancy.toFixed(1)}%"></span></div>
                        <div class="owner-mini-meta" style="margin-top: 16px;">${(trip.amenities || []).slice(0, 4).map((item) => `<span class="owner-pill info" style="font-size: 0.65rem; padding: 4px 8px;">${escapeHtml(item)}</span>`).join('')}</div>
                    </article>
                `;
            }).join('')
            : '<div class="owner-empty-state"><i class="fas fa-road"></i>No upcoming trips scheduled yet.</div>';
    }

    function renderRevenuePage() {
        const stats = state.stats || {};
        setText('ownerRevenueDaily', formatCurrency(stats.daily_revenue || 0));
        setText('ownerRevenueWeekly', formatCurrency(stats.weekly_revenue || 0));
        setText('ownerRevenueMonthly', formatCurrency(stats.monthly_revenue || 0));

        const revenueRows = aggregateRevenueByRoute(state.bookings);
        const insights = document.getElementById('ownerRevenueInsights');
        if (insights) {
            if (!revenueRows.length) {
                insights.innerHTML = '<div class="owner-empty-state"><i class="fas fa-wallet"></i>No confirmed revenue found yet.</div>';
            } else {
                const topRoute = revenueRows[0];
                const bestLift = [...revenueRows].sort((left, right) => right.lift - left.lift)[0];
                insights.innerHTML = `
                    <div class="owner-insight-item"><strong>Top route revenue</strong><div class="owner-card-subtitle">${escapeHtml(topRoute.route)} generated ${formatCurrency(topRoute.finalRevenue)}.</div></div>
                    <div class="owner-insight-item"><strong>Best pricing lift</strong><div class="owner-card-subtitle">${escapeHtml(bestLift.route)} improved revenue by ${bestLift.lift.toFixed(1)}%.</div></div>
                    <div class="owner-insight-item"><strong>Monthly optimized revenue</strong><div class="owner-card-subtitle">${formatCurrency(stats.monthly_revenue || 0)} from confirmed bookings this month.</div></div>
                `;
            }
        }

        const tableBody = document.getElementById('ownerRevenueRoutesBody');
        if (tableBody) {
            tableBody.innerHTML = revenueRows.length
                ? revenueRows.map((route) => `
                    <tr>
                        <td>${escapeHtml(route.route)}</td>
                        <td>${route.bookings}</td>
                        <td>${formatCurrency(route.baseFare)}</td>
                        <td>${formatCurrency(route.finalRevenue)}</td>
                        <td><span class="owner-pill ${route.lift >= 0 ? 'success' : 'danger'}">${route.lift >= 0 ? '+' : ''}${route.lift.toFixed(1)}%</span></td>
                    </tr>
                `).join('')
                : '<tr><td colspan="5" class="owner-empty-state">No route revenue available yet.</td></tr>';
        }

        const canvas = document.getElementById('ownerRevenueRouteChart');
        if (!canvas || typeof Chart === 'undefined') return;
        destroyChart('revenueRoutes');
        const topRoutes = revenueRows.slice(0, 6);
        canvas.style.height = `${Math.max(280, topRoutes.length * 68)}px`;

        charts.revenueRoutes = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels: topRoutes.map((item) => buildRevenueChartLabel(item.route)),
                datasets: [
                    {
                        label: 'Optimized revenue',
                        data: topRoutes.map((item) => item.finalRevenue),
                        backgroundColor: 'hsla(220, 74%, 48%, 0.9)',
                        hoverBackgroundColor: 'hsl(220, 74%, 38%)',
                        borderRadius: 10,
                        borderSkipped: false,
                        barThickness: 18,
                    },
                    {
                        label: 'Base fare total',
                        data: topRoutes.map((item) => item.baseFare),
                        backgroundColor: 'hsla(355, 70%, 58%, 0.42)',
                        hoverBackgroundColor: 'hsla(355, 70%, 48%, 0.55)',
                        borderColor: 'hsla(355, 70%, 48%, 0.75)',
                        borderWidth: 1,
                        borderRadius: 10,
                        borderSkipped: false,
                        barThickness: 18,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                layout: {
                    padding: {
                        left: 4,
                        right: 12,
                        top: 6,
                        bottom: 0,
                    },
                },
                plugins: { 
                    legend: {
                        display: true,
                        position: 'bottom',
                        labels: {
                            usePointStyle: true,
                            boxWidth: 10,
                            padding: 18,
                        },
                    },
                    tooltip: {
                        backgroundColor: 'hsl(220, 74%, 15%)',
                        padding: 12,
                        cornerRadius: 10,
                        callbacks: {
                            title: (tooltipItems) => {
                                const row = topRoutes[tooltipItems?.[0]?.dataIndex || 0];
                                return row?.route || 'Route revenue';
                            },
                            label: (context) => `${context.dataset.label}: ${formatCurrency(context.raw)}`,
                        },
                    }
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        grid: { color: 'rgba(15, 23, 42, 0.08)' },
                        ticks: {
                            callback: (value) => formatCompactCurrency(value),
                            maxTicksLimit: 5,
                        }
                    },
                    y: {
                        grid: { display: false },
                        ticks: {
                            color: '#0f172a',
                            font: { size: 11, weight: '600' },
                        },
                    }
                }
            },
        });
    }

    function renderDemandForecastPage() {
        const routes = toArray(state.demandForecast, 'routes');
        const suggestionContainer = document.getElementById('ownerDemandForecastSuggestions');
        const cardsContainer = document.getElementById('ownerDemandForecastCards');
        if (suggestionContainer) {
            suggestionContainer.innerHTML = routes.length
                ? routes.slice(0, 3).map((route) => `
                    <div class="owner-insight-item" style="border-left: 4px solid var(--owner-accent);">
                        <strong style="font-size: 1.1rem; color: var(--owner-secondary); display: block; margin-bottom: 8px;">${escapeHtml(route.route_label)}</strong>
                        <div class="owner-card-subtitle">Potential revenue optimization: <span style="color: var(--owner-success); font-weight: 700;">High</span></div>
                        <div class="owner-card-subtitle">Smart Assignment: ${route.suggested_extra_buses || 0} additional vehicles</div>
                    </div>
                `).join('')
                : '<div class="owner-empty-state"><i class="fas fa-brain"></i>No forecast available for your operator routes.</div>';
        }
        if (cardsContainer) {
            cardsContainer.innerHTML = routes.length
                ? routes.map((route) => `
                    <article class="owner-forecast-card" style="position: relative;">
                        <i class="fas fa-chart-line" style="position: absolute; right: 20px; top: 20px; color: var(--owner-primary); opacity: 0.1; font-size: 2rem;"></i>
                        <h4 style="padding-right: 40px;">${escapeHtml(route.route_label)}</h4>
                        <div class="owner-mini-meta">
                            <span><i class="fas fa-bus"></i> Assigned: ${route.buses_assigned || 0}</span>
                            <span><i class="fas fa-users"></i> Capacity: ${route.total_capacity || 0}</span>
                        </div>
                        <div style="margin-top: 15px;">
                            ${route.forecast.slice(0, 4).map((item) => `
                                <div class="owner-metric-row">
                                    <span style="font-weight: 600;">${escapeHtml(formatDate(item.travel_date))}</span>
                                    <span class="owner-pill ${statusBadgeClass(item.demand_level)}" style="font-size: 0.72rem;">
                                        ${escapeHtml(String(item.demand_level || 'medium').replace(/_/g, ' '))}
                                    </span>
                                </div>
                            `).join('')}
                        </div>
                        <div style="margin-top: 18px; padding-top: 15px; border-top: 1px solid var(--owner-border);">
                            <small style="color: var(--owner-muted); font-weight: 700; text-transform: uppercase; font-size: 0.65rem; letter-spacing: 0.05em;">AI Recommendation</small>
                            <div style="color: var(--owner-secondary); font-weight: 700; margin-top: 4px;">
                                Deploy ${route.suggested_extra_buses || 0} extra buses to handle surges.
                            </div>
                        </div>
                    </article>
                `).join('')
                : '<div class="owner-empty-state"><i class="fas fa-chart-line"></i>No route forecasts available.</div>';
        }

        const canvas = document.getElementById('ownerDemandForecastChart');
        if (!canvas || typeof Chart === 'undefined' || !routes.length) return;
        destroyChart('demandForecast');
        const seriesMap = {};
        routes.forEach((route) => {
            (route.forecast || []).forEach((item) => {
                const key = item.travel_date;
                if (!seriesMap[key]) seriesMap[key] = [];
                seriesMap[key].push(Number(item.predicted_demand || 0));
            });
        });
        const labels = Object.keys(seriesMap).sort();
        const values = labels.map((label) => {
            const items = seriesMap[label];
            return items.reduce((sum, value) => sum + value, 0) / (items.length || 1);
        });
        charts.demandForecast = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels: labels.map(formatDate),
                datasets: [{
                    label: 'Average Demand',
                    data: values,
                    borderColor: 'hsl(33, 100%, 50%)',
                    backgroundColor: 'hsla(33, 100%, 50%, 0.1)',
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: 'hsl(33, 100%, 50%)',
                    pointBorderColor: '#fff',
                    pointHoverRadius: 6,
                    borderWidth: 3
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { 
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: 'hsl(220, 74%, 15%)',
                        padding: 12,
                        cornerRadius: 10
                    }
                },
                scales: {
                    x: { grid: { display: false } },
                    y: { 
                        beginAtZero: true,
                        grid: { color: 'rgba(0,0,0,0.05)' }
                    }
                }
            },
        });
    }

    function renderAmenitiesCurrent(bus) {
        const container = document.getElementById('ownerAmenitiesCurrentList');
        if (!container) return;
        container.innerHTML = bus
            ? ((bus.amenities || []).length
                ? (bus.amenities || []).map((item) => `<div class="owner-insight-item"><strong>${escapeHtml(item)}</strong><div class="owner-card-subtitle">Visible to passengers during bus search and bus details.</div></div>`).join('')
                : '<div class="owner-empty-state"><i class="fas fa-star"></i>No amenities configured for this bus yet.</div>')
            : '<div class="owner-empty-state"><i class="fas fa-star"></i>Select a bus to review its onboard services.</div>';
    }

    async function saveAmenities() {
        const busId = document.getElementById('ownerAmenitiesBus')?.value;
        if (!busId) {
            showMessage('Select a bus before saving amenities.', 'warning');
            return;
        }
        try {
            await api.updateBus(busId, { amenities: getSelectedAmenities('ownerAmenitiesChecklist').join(', ') });
            showMessage('Bus amenities updated successfully.', 'success');
            await loadBuses();
            renderAmenitiesCurrent(getBusById(busId));
        } catch (error) {
            showMessage(error.message || 'Unable to update bus amenities.', 'danger');
        }
    }

    async function loadSafetySeats(busId) {
        const tbody = document.getElementById('ownerSafetySeatTableBody');
        if (!tbody) return;
        if (!busId) {
            tbody.innerHTML = '<tr><td colspan="5" class="owner-empty-state">Select a bus to configure women priority seating.</td></tr>';
            return;
        }
        tbody.innerHTML = '<tr><td colspan="5" class="owner-loading-state">Loading seat layout...</td></tr>';
        try {
            const payload = await api.getSeatAvailability(busId);
            state.safetySeats = toArray(payload, 'seats');
            if (!state.safetySeats.length) {
                tbody.innerHTML = '<tr><td colspan="5" class="owner-empty-state">No seat layout configured for this bus yet. Generate it from the bus management page first.</td></tr>';
                setText('ownerSafetyConfiguredSeats', 0);
                setText('ownerSafetyPinkSeatCount', 0);
                setText('ownerSafetyLadiesOnlyCount', 0);
                return;
            }
            tbody.innerHTML = state.safetySeats.map((seat, index) => `
                <tr>
                    <td>${escapeHtml(seat.seat_number)}</td>
                    <td>${Number(seat.row_number || 0)} / ${Number(seat.column_number || 0)}</td>
                    <td>${seat.is_window ? 'Yes' : 'No'}</td>
                    <td><input type="checkbox" data-safety-pink="${index}" ${seat.is_pink_seat ? 'checked' : ''}></td>
                    <td>
                        <select class="owner-select" data-safety-seat-type="${index}">
                            <option value="standard" ${seat.seat_type === 'standard' ? 'selected' : ''}>Standard</option>
                            <option value="premium" ${seat.seat_type === 'premium' ? 'selected' : ''}>Premium</option>
                            <option value="sleeper" ${seat.seat_type === 'sleeper' ? 'selected' : ''}>Sleeper</option>
                            <option value="ladies_only" ${seat.seat_type === 'ladies_only' ? 'selected' : ''}>Ladies Only</option>
                        </select>
                    </td>
                </tr>
            `).join('');
            updateSafetyStats();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="5" class="owner-empty-state">Unable to load seat safety configuration.</td></tr>';
        }
    }

    function updateSafetyStats() {
        const seats = state.safetySeats || [];
        setText('ownerSafetyConfiguredSeats', seats.length);
        setText('ownerSafetyPinkSeatCount', seats.filter((seat) => seat.is_pink_seat).length);
        setText('ownerSafetyLadiesOnlyCount', seats.filter((seat) => seat.seat_type === 'ladies_only').length);
    }

    function syncSafetySeatStateFromInputs() {
        state.safetySeats = (state.safetySeats || []).map((seat, index) => ({
            ...seat,
            is_pink_seat: Boolean(document.querySelector(`[data-safety-pink="${index}"]`)?.checked),
            seat_type: document.querySelector(`[data-safety-seat-type="${index}"]`)?.value || seat.seat_type || 'standard',
        }));
        updateSafetyStats();
    }

    async function saveSafetyLayout() {
        const busId = document.getElementById('ownerSafetyBus')?.value;
        if (!busId || !(state.safetySeats || []).length) {
            showMessage('Select a bus with seat inventory before saving safety settings.', 'warning');
            return;
        }
        syncSafetySeatStateFromInputs();
        try {
            await api.updateSeatAvailability(busId, { seats: state.safetySeats });
            showMessage('Safety layout updated successfully.', 'success');
            await loadSafetySeats(busId);
        } catch (error) {
            showMessage(error.message || 'Unable to save safety layout.', 'danger');
        }
    }

    async function loadNotificationsPage() {
        await loadNotifications();
        const container = document.getElementById('ownerNotificationsList');
        if (!container) return;
        container.innerHTML = state.notifications.length
            ? state.notifications.map((notification) => `
                <article class="owner-notification-card">
                    <h4>${escapeHtml(notification.title || 'Notification')}</h4>
                    <div class="owner-card-subtitle">${escapeHtml(notification.message || '')}</div>
                    <div class="owner-mini-meta">
                        <span>${escapeHtml(formatDateTime(notification.created_at))}</span>
                        <span class="owner-pill ${notification.is_read ? 'info' : 'warning'}">${notification.is_read ? 'Read' : 'Unread'}</span>
                    </div>
                    ${notification.is_read ? '' : `<div class="owner-button-row" style="margin-top:12px;"><button class="owner-btn ghost" type="button" data-mark-notification="${notification.id}">Mark read</button></div>`}
                </article>
            `).join('')
            : '<div class="owner-empty-state"><i class="fas fa-bell-slash"></i>No notifications available right now.</div>';
    }

    async function markNotificationRead(notificationId) {
        try {
            await api.markNotificationRead(notificationId);
            await loadNotificationsPage();
        } catch (error) {
            showMessage(error.message || 'Unable to update notification.', 'danger');
        }
    }

    async function markAllNotificationsRead() {
        const unread = state.notifications.filter((item) => !item.is_read);
        if (!unread.length) return;
        try {
            await Promise.all(unread.map((item) => api.markNotificationRead(item.id)));
            await loadNotificationsPage();
            showMessage('All notifications marked as read.', 'success');
        } catch (error) {
            showMessage(error.message || 'Unable to mark notifications as read.', 'danger');
        }
    }

    async function initializeDashboardPage() {
        await Promise.all([loadStats(), loadBookings(), loadUpcomingTrips(), loadDemandForecast()]);
        renderDashboardStats();
        renderDashboardRevenueChart();
        renderDashboardTables();
        renderDashboardDemandAlerts();
    }

    async function initializeBusesPage() {
        await Promise.all([loadRoutes(), loadBuses(), loadPlaceOptions()]);
        renderAmenityChecklist('ownerBusAmenityChecklist', []);
        populateBusAndRouteOptions();
        renderBusTable();
        resetBusNewRouteFields();
        setBusNewRouteFieldsVisibility(false);
        document.getElementById('ownerBusForm')?.addEventListener('submit', saveBusForm);
        document.getElementById('ownerBusResetButton')?.addEventListener('click', resetBusForm);
        document.getElementById('ownerBusRoute')?.addEventListener('change', syncManualRouteFieldsFromSelection);
        document.getElementById('ownerBusRouteFrom')?.addEventListener('input', syncRouteSelectionFromManualFields);
        document.getElementById('ownerBusRouteTo')?.addEventListener('input', syncRouteSelectionFromManualFields);
        document.getElementById('ownerGenerateSeatLayoutButton')?.addEventListener('click', generateSeatLayout);
        document.getElementById('ownerLoadSeatInventoryButton')?.addEventListener('click', async () => {
            const busId = document.getElementById('ownerSeatBuilderBus')?.value;
            if (busId) await previewSeatInventory(busId);
        });
        document.getElementById('ownerSeatBuilderBus')?.addEventListener('change', async (event) => {
            if (event.target.value) await previewSeatInventory(event.target.value);
        });
    }

    async function initializeRoutesPage() {
        await Promise.all([loadRoutes(), loadBuses()]);
        renderRouteTable();
        document.getElementById('ownerRouteForm')?.addEventListener('submit', saveRouteForm);
    }

    async function initializeAddStopsPage() {
        await loadBuses();
        populateBusAndRouteOptions();
        document.getElementById('ownerAddStopsBus')?.addEventListener('change', async (event) => {
            await loadStopsForBus(event.target.value, 'ownerAddStopsBody', 'ownerAddStopsRoute', false);
        });
        document.getElementById('ownerAddStopRowButton')?.addEventListener('click', () => {
            const tbody = document.getElementById('ownerAddStopsBody');
            if (!tbody) return;
            if (tbody.querySelector('.owner-empty-state')) tbody.innerHTML = '';
            tbody.insertAdjacentHTML('beforeend', createStopRow({}));
        });
        document.getElementById('ownerSaveStopsButton')?.addEventListener('click', saveStops);
    }

    async function initializeStopStatusPage() {
        await loadBuses();
        populateBusAndRouteOptions();
        document.getElementById('ownerStopStatusBus')?.addEventListener('change', async (event) => {
            const bus = getBusById(event.target.value);
            setText('ownerStopStatusRouteLabel', bus ? formatRoute(bus.route) : 'Select a bus to view its route progress.');
            await loadStopsForBus(event.target.value, 'ownerStopStatusBody', null, true);
        });
    }

    async function initializeBookingsPage() {
        await loadBookings();
        renderBookings('ownerBookingsBody', { columns: 6, status: 'all' });
        document.getElementById('ownerBookingsStatusFilter')?.addEventListener('change', (event) => {
            renderBookings('ownerBookingsBody', { columns: 6, status: event.target.value });
        });
    }

    async function initializeUpcomingTripsPage() {
        await loadUpcomingTrips();
        renderUpcomingTripsPage();
    }

    async function initializeBookingHistoryPage() {
        await loadBookings();
        renderBookings('ownerBookingHistoryBody', { columns: 6, status: 'all' });
    }

    async function initializeRevenuePage() {
        await Promise.all([loadStats(), loadBookings()]);
        renderRevenuePage();
    }

    async function initializeDemandForecastPage() {
        await loadDemandForecast();
        renderDemandForecastPage();
    }

    async function initializeBusFeaturesPage() {
        await loadBuses();
        populateBusAndRouteOptions();
        renderAmenityChecklist('ownerAmenitiesChecklist', []);
        document.getElementById('ownerAmenitiesBus')?.addEventListener('change', (event) => {
            const bus = getBusById(event.target.value);
            renderAmenityChecklist('ownerAmenitiesChecklist', bus?.amenities || []);
            renderAmenitiesCurrent(bus);
        });
        document.getElementById('ownerAmenitiesSaveButton')?.addEventListener('click', saveAmenities);
    }

    async function initializeSafetyPage() {
        await loadBuses();
        populateBusAndRouteOptions();
        document.getElementById('ownerSafetyBus')?.addEventListener('change', async (event) => {
            await loadSafetySeats(event.target.value);
        });
        document.getElementById('ownerSafetySaveButton')?.addEventListener('click', saveSafetyLayout);
        document.getElementById('ownerSafetyMarkFrontRowsButton')?.addEventListener('click', async () => {
            if (!(state.safetySeats || []).length) {
                showMessage('Load a bus seat layout before applying pink seats.', 'warning');
                return;
            }
            const firstRow = Math.min(...state.safetySeats.map((seat) => Number(seat.row_number || 0)));
            state.safetySeats = state.safetySeats.map((seat) => ({ ...seat, is_pink_seat: Number(seat.row_number || 0) === firstRow }));
            const busId = document.getElementById('ownerSafetyBus')?.value;
            if (busId) await loadSafetySeats(busId);
        });
    }

    async function initializeNotificationsPage() {
        await loadNotificationsPage();
        document.getElementById('ownerMarkAllNotificationsButton')?.addEventListener('click', markAllNotificationsRead);
    }

    function bindDocumentActions() {
        document.addEventListener('click', async (event) => {
            const editBusButton = event.target.closest('[data-edit-bus]');
            if (editBusButton) {
                fillBusForm(editBusButton.getAttribute('data-edit-bus'));
                return;
            }
            const removeStopButton = event.target.closest('[data-remove-stop-row]');
            if (removeStopButton) {
                removeStopButton.closest('tr')?.remove();
                return;
            }
            const stopUpdateButton = event.target.closest('[data-stop-update]');
            if (stopUpdateButton) {
                await updateStopStatus(stopUpdateButton.getAttribute('data-stop-update'), stopUpdateButton.getAttribute('data-stop-state'));
                return;
            }
            const markNotificationButton = event.target.closest('[data-mark-notification]');
            if (markNotificationButton) {
                await markNotificationRead(markNotificationButton.getAttribute('data-mark-notification'));
            }
        });

        document.addEventListener('change', (event) => {
            if (event.target.matches('[data-safety-pink], [data-safety-seat-type]')) {
                syncSafetySeatStateFromInputs();
            }
        });
    }

    async function initializeCurrentPage() {
        await loadNotifications();
        switch (currentTab) {
            case 'dashboard':
                await initializeDashboardPage();
                break;
            case 'buses':
                await initializeBusesPage();
                break;
            case 'routes':
                await initializeRoutesPage();
                break;
            case 'add-stops':
                await initializeAddStopsPage();
                break;
            case 'stop-status':
                await initializeStopStatusPage();
                break;
            case 'bookings':
                await initializeBookingsPage();
                break;
            case 'upcoming-trips':
                await initializeUpcomingTripsPage();
                break;
            case 'booking-history':
                await initializeBookingHistoryPage();
                break;
            case 'revenue':
                await initializeRevenuePage();
                break;
            case 'demand-forecast':
                await initializeDemandForecastPage();
                break;
            case 'bus-features':
                await initializeBusFeaturesPage();
                break;
            case 'safety':
                await initializeSafetyPage();
                break;
            case 'notifications':
                await initializeNotificationsPage();
                break;
            default:
                break;
        }
    }

    document.addEventListener('DOMContentLoaded', async () => {
        decorateProfileAvatar();
        bindLogout();
        bindDocumentActions();
        try {
            await initializeCurrentPage();
        } catch (error) {
            console.error('Owner portal initialization failed:', error);
            showMessage(error.message || 'Unable to load the operator workspace.', 'danger');
        }
    });
})();
