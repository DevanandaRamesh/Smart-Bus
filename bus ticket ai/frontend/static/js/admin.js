;(function () {
    const api = window.api
    const charts = {}
    const MEMBERSHIP_OPTIONS = ['regular', 'silver', 'gold', 'platinum']
    const CHART_FONT_FAMILY = 'Outfit, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
    const CHART_COLORS = {
        text: '#162337',
        muted: '#5f6f86',
        grid: 'rgba(16, 35, 63, 0.08)',
        gridSoft: 'rgba(16, 35, 63, 0.04)',
    }
    const state = {
        stats: {},
        analytics: {},
        users: [],
        buses: [],
        routes: [],
        bookings: [],
        payments: [],
        fraud: { alerts: [], summary: {} },
        notifications: [],
        peakDays: [],
        pricingRules: [],
        mlDashboard: {},
        mlInsights: {},
        inspectedBusSeats: null,
        report: null,
        reportPeriod: 'monthly',
    }

    function $(id) {
        return document.getElementById(id)
    }

    function qsa(selector, root = document) {
        return Array.from(root.querySelectorAll(selector))
    }

    function currentTab() {
        return document.body.dataset.adminTab || 'dashboard'
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;')
    }

    function asNumber(value) {
        const numeric = Number(value)
        return Number.isFinite(numeric) ? numeric : 0
    }

    function formatCurrencyINR(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            maximumFractionDigits: 0,
        }).format(asNumber(amount))
    }

    function formatDateTime(value) {
        if (!value) return '--'
        const date = new Date(value)
        if (Number.isNaN(date.getTime())) return '--'
        return date.toLocaleString('en-IN', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        })
    }

    function formatDateOnly(value) {
        if (!value) return '--'
        const date = new Date(value)
        if (Number.isNaN(date.getTime())) return '--'
        return date.toLocaleDateString('en-IN', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
        })
    }

    function formatPercent(value) {
        return `${asNumber(value).toFixed(1)}%`
    }

    function formatCompactNumber(value) {
        return new Intl.NumberFormat('en-IN', {
            notation: 'compact',
            maximumFractionDigits: 1,
        }).format(asNumber(value))
    }

    function formatCompactCurrencyINR(amount) {
        return `₹${new Intl.NumberFormat('en-IN', {
            notation: 'compact',
            maximumFractionDigits: 1,
        }).format(asNumber(amount))}`
    }

    function getFullName(user) {
        if (!user) return 'Unknown user'
        const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ').trim()
        return fullName || user.username || user.email || 'Unknown user'
    }

    function normalizeList(payload, keys = []) {
        if (Array.isArray(payload)) return payload
        for (const key of keys) {
            if (Array.isArray(payload?.[key])) {
                return payload[key]
            }
        }
        if (Array.isArray(payload?.results)) return payload.results
        return []
    }

    function settleValue(result, fallback) {
        if (result.status === 'fulfilled') return result.value
        console.warn('Admin portal request failed:', result.reason)
        return fallback
    }

    function routeLabel(source, destination) {
        const from = String(source || '').trim()
        const to = String(destination || '').trim()
        return from && to ? `${from} -> ${to}` : from || to || 'Route unavailable'
    }

    function routeKey(routeLike) {
        if (!routeLike) return 'unknown-route'
        const routeId = routeLike.id || routeLike.route_id
        if (routeId) return String(routeId)
        return `${String(routeLike.source || '').trim().toLowerCase()}::${String(routeLike.destination || '').trim().toLowerCase()}`
    }

    function periodLabel(period) {
        switch (String(period || '').toLowerCase()) {
            case 'weekly':
                return 'Weekly'
            case 'yearly':
                return 'Yearly'
            default:
                return 'Monthly'
        }
    }

    function safeFileLabel(value) {
        return String(value || 'report')
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9-_]+/g, '-')
            .replace(/^-+|-+$/g, '') || 'report'
    }

    function downloadFile(filename, content, mimeType) {
        const blob = new Blob([content], { type: mimeType })
        const url = URL.createObjectURL(blob)
        const anchor = document.createElement('a')
        anchor.href = url
        anchor.download = filename
        document.body.appendChild(anchor)
        anchor.click()
        anchor.remove()
        window.setTimeout(() => URL.revokeObjectURL(url), 250)
    }

    function addAlert(message, type = 'info') {
        const stack = $('adminAlertStack')
        if (!stack) return
        const node = document.createElement('div')
        node.className = `admin-alert ${type}`
        node.textContent = message
        stack.prepend(node)
        window.setTimeout(() => {
            node.remove()
        }, 4200)
    }

    function upsertChart(name, canvasId, config) {
        const canvas = $(canvasId)
        if (!canvas || !window.Chart) return
        if (charts[name]) charts[name].destroy()
        charts[name] = new window.Chart(canvas, config)
    }

    function deepMerge(base, override) {
        if (Array.isArray(base) || Array.isArray(override)) {
            return override !== undefined ? override : base
        }
        if (!base || typeof base !== 'object') return override !== undefined ? override : base
        if (!override || typeof override !== 'object') return override !== undefined ? override : base

        const merged = { ...base }
        Object.keys(override).forEach((key) => {
            merged[key] = key in base ? deepMerge(base[key], override[key]) : override[key]
        })
        return merged
    }

    function createLegendOptions(display = false) {
        return {
            display,
            position: 'bottom',
            labels: {
                color: CHART_COLORS.text,
                usePointStyle: true,
                pointStyle: 'circle',
                boxWidth: 10,
                boxHeight: 10,
                padding: 18,
                font: {
                    family: CHART_FONT_FAMILY,
                    size: 12,
                    weight: '700',
                },
            },
        }
    }

    function createTooltipOptions(labelFormatter) {
        return {
            backgroundColor: '#10233f',
            titleColor: '#ffffff',
            bodyColor: '#f8fafc',
            borderColor: 'rgba(255, 255, 255, 0.1)',
            borderWidth: 1,
            padding: 12,
            cornerRadius: 14,
            displayColors: true,
            callbacks: {
                label(context) {
                    if (typeof labelFormatter === 'function') {
                        return labelFormatter(context)
                    }
                    const value = typeof context.parsed === 'object'
                        ? context.parsed.x ?? context.parsed.y
                        : context.parsed
                    return `${context.dataset.label || 'Value'}: ${new Intl.NumberFormat('en-IN').format(asNumber(value))}`
                },
            },
        }
    }

    function createCartesianScales({ indexAxis = 'x', x = {}, y = {} } = {}) {
        return {
            x: deepMerge({
                beginAtZero: true,
                grid: {
                    color: CHART_COLORS.grid,
                },
                border: {
                    display: false,
                },
                ticks: {
                    color: CHART_COLORS.muted,
                    padding: 8,
                    font: {
                        family: CHART_FONT_FAMILY,
                        size: 12,
                        weight: '600',
                    },
                },
            }, x),
            y: deepMerge({
                grid: {
                    color: indexAxis === 'y' ? CHART_COLORS.gridSoft : CHART_COLORS.grid,
                    display: indexAxis !== 'y',
                },
                border: {
                    display: false,
                },
                ticks: {
                    color: CHART_COLORS.text,
                    padding: 8,
                    font: {
                        family: CHART_FONT_FAMILY,
                        size: 12,
                        weight: '700',
                    },
                },
            }, y),
        }
    }

    function buildChartOptions(overrides = {}) {
        return deepMerge({
            responsive: true,
            maintainAspectRatio: false,
            animation: {
                duration: 280,
            },
            interaction: {
                intersect: false,
                mode: 'nearest',
            },
            layout: {
                padding: {
                    top: 6,
                    right: 8,
                    bottom: 0,
                    left: 0,
                },
            },
            plugins: {
                legend: createLegendOptions(false),
                tooltip: createTooltipOptions(),
            },
        }, overrides)
    }

    function buildCartesianChartOptions(overrides = {}, scaleOverrides = {}) {
        const indexAxis = overrides.indexAxis || 'x'
        return buildChartOptions(deepMerge({
            scales: createCartesianScales({ indexAxis, ...scaleOverrides }),
        }, overrides))
    }

    function formatRouteChartLabel(label) {
        const raw = String(label || '').trim()
        if (!raw) return '--'
        const routeParts = raw.split(/\s*->\s*/)
        if (routeParts.length === 2) {
            return [routeParts[0], `to ${routeParts[1]}`]
        }
        if (raw.length <= 18) return raw

        const words = raw.split(/\s+/)
        const lines = []
        let currentLine = ''
        words.forEach((word) => {
            const nextLine = currentLine ? `${currentLine} ${word}` : word
            if (nextLine.length > 18 && currentLine) {
                lines.push(currentLine)
                currentLine = word
            } else {
                currentLine = nextLine
            }
        })
        if (currentLine) lines.push(currentLine)
        return lines
    }

    function applySearchFilter() {
        const term = String($('adminSearchInput')?.value || '').trim().toLowerCase()
        qsa('[data-filterable] tbody tr[data-search]').forEach((row) => {
            row.style.display = !term || row.dataset.search.includes(term) ? '' : 'none'
        })
    }

    function setAdminProfile() {
        const rawName = document.body.dataset.profileName || 'Admin'
        const initials = rawName
            .split(/\s+/)
            .filter(Boolean)
            .map((part) => part[0])
            .join('')
            .slice(0, 2)
            .toUpperCase() || 'A'
        if ($('adminProfileAvatar')) {
            $('adminProfileAvatar').textContent = initials
        }
    }

    function getPassengers() {
        return state.users.filter((user) => user.role === 'user' || user.role === 'passenger')
    }

    function getOperators() {
        return state.users.filter((user) => user.role === 'bus_owner')
    }

    function getConfirmedBookings() {
        return state.bookings.filter((booking) => booking.booking_status === 'confirmed')
    }

    function getRouteMetrics() {
        const metrics = new Map()

        state.routes.forEach((route) => {
            const key = routeKey(route)
            metrics.set(key, {
                key,
                id: route.id || null,
                source: route.source || '',
                destination: route.destination || '',
                label: routeLabel(route.source, route.destination),
                baseFare: asNumber(route.base_fare),
                duration: asNumber(route.duration),
                isActive: route.is_active !== false,
                operator: '',
                busCount: 0,
                demand: 0,
                confirmedBookings: 0,
                revenue: 0,
                baseFareTotal: 0,
                avgOccupancy: 0,
                next7DayAvgDemand: 0,
                peakForecastDay: '--',
            })
        })

        state.buses.forEach((bus) => {
            const route = bus.route || {}
            const key = routeKey(route)
            if (!metrics.has(key)) {
                metrics.set(key, {
                    key,
                    id: route.id || null,
                    source: route.source || '',
                    destination: route.destination || '',
                    label: routeLabel(route.source, route.destination),
                    baseFare: asNumber(route.base_fare),
                    duration: asNumber(route.duration),
                    isActive: route.is_active !== false,
                    operator: '',
                    busCount: 0,
                    demand: 0,
                    confirmedBookings: 0,
                    revenue: 0,
                    baseFareTotal: 0,
                    avgOccupancy: 0,
                    next7DayAvgDemand: 0,
                    peakForecastDay: '--',
                })
            }
            const metric = metrics.get(key)
            metric.busCount += 1
            if (!metric.operator) {
                metric.operator = bus.agency?.name || ''
            }
        })

        getConfirmedBookings().forEach((booking) => {
            const route = booking.schedule?.bus?.route || {}
            const key = routeKey(route)
            if (!metrics.has(key)) {
                metrics.set(key, {
                    key,
                    id: route.id || null,
                    source: route.source || '',
                    destination: route.destination || '',
                    label: routeLabel(route.source, route.destination),
                    baseFare: asNumber(booking.base_fare),
                    duration: asNumber(route.duration),
                    isActive: true,
                    operator: booking.schedule?.bus?.agency?.name || '',
                    busCount: 0,
                    demand: 0,
                    confirmedBookings: 0,
                    revenue: 0,
                    baseFareTotal: 0,
                    avgOccupancy: 0,
                    next7DayAvgDemand: 0,
                    peakForecastDay: '--',
                })
            }
            const metric = metrics.get(key)
            metric.confirmedBookings += 1
            metric.revenue += asNumber(booking.final_price)
            metric.baseFareTotal += asNumber(booking.base_fare)
        })

        normalizeList(state.analytics, ['route_demand']).forEach((item) => {
            const key = routeKey({
                source: item.schedule__bus__route__source,
                destination: item.schedule__bus__route__destination,
            })
            if (!metrics.has(key)) return
            const metric = metrics.get(key)
            metric.demand = Math.max(metric.demand, asNumber(item.demand))
            metric.revenue = Math.max(metric.revenue, asNumber(item.revenue))
        })

        normalizeList(state.analytics?.seasonal_forecast, ['top_route_forecasts']).forEach((item) => {
            const [source, destination] = String(item.route || '').split(' to ')
            const key = routeKey({ source, destination })
            if (!metrics.has(key)) return
            const metric = metrics.get(key)
            metric.next7DayAvgDemand = asNumber(item.next_7_day_avg_demand)
            metric.peakForecastDay = item.peak_forecast_day || '--'
        })

        normalizeList(state.analytics, ['occupancy_heatmap']).forEach((item) => {
            const [source, destination] = String(item.route || '').split(' to ')
            const key = routeKey({ source, destination })
            if (!metrics.has(key)) return
            metrics.get(key).avgOccupancy = asNumber(item.avg_occupancy)
        })

        return Array.from(metrics.values()).sort((left, right) => {
            return right.revenue - left.revenue || right.demand - left.demand || left.label.localeCompare(right.label)
        })
    }

    function getMembershipDistribution() {
        const distribution = {
            regular: 0,
            silver: 0,
            gold: 0,
            platinum: 0,
        }
        getPassengers().forEach((user) => {
            const plan = String(user.membership_type || 'regular').toLowerCase()
            distribution[plan] = (distribution[plan] || 0) + 1
        })
        return distribution
    }

    function getRevenueByDay() {
        const buckets = new Map()
        getConfirmedBookings().forEach((booking) => {
            const key = String(booking.booking_time || '').slice(0, 10)
            if (!key) return
            buckets.set(key, (buckets.get(key) || 0) + asNumber(booking.final_price))
        })
        return Array.from(buckets.entries())
            .sort((left, right) => left[0].localeCompare(right[0]))
            .slice(-10)
            .map(([date, total]) => ({ date, total }))
    }

    function setSidebarBadges() {
        const unresolvedFraud = state.fraud.alerts.filter((alert) => !alert.is_resolved).length
        const unreadNotifications = state.notifications.filter((notification) => !notification.is_read).length
        if ($('adminFraudSidebarBadge')) $('adminFraudSidebarBadge').textContent = String(unresolvedFraud)
        if ($('adminNotificationSidebarBadge')) $('adminNotificationSidebarBadge').textContent = String(unreadNotifications)
    }

    function renderDashboard() {
        const routeMetrics = getRouteMetrics()
        const confirmedBookings = getConfirmedBookings()
        const unresolvedFraud = state.fraud.alerts.filter((alert) => !alert.is_resolved).length
        const activeRoutes = routeMetrics.filter((route) => route.isActive).length
        const demandWatchCount = routeMetrics.filter((route) => route.next7DayAvgDemand >= 70 || route.avgOccupancy >= 80).length
        const paidBookings = state.bookings.filter((booking) => booking.payment_status === 'paid').length
        const membershipDistribution = getMembershipDistribution()
        const premiumMembers =
            asNumber(membershipDistribution.silver) +
            asNumber(membershipDistribution.gold) +
            asNumber(membershipDistribution.platinum)
        const totalRevenue =
            asNumber(state.stats.total_revenue) ||
            confirmedBookings.reduce((sum, booking) => sum + asNumber(booking.final_price), 0)

        if ($('adminStatUsers')) $('adminStatUsers').textContent = String(state.users.length)
        if ($('adminStatOperators')) $('adminStatOperators').textContent = String(getOperators().length)
        if ($('adminStatBuses')) $('adminStatBuses').textContent = String(state.buses.length)
        if ($('adminStatBookings')) $('adminStatBookings').textContent = String(state.bookings.length)
        if ($('adminStatRevenue')) $('adminStatRevenue').textContent = formatCurrencyINR(totalRevenue)
        if ($('adminStatRoutes')) $('adminStatRoutes').textContent = String(activeRoutes)
        if ($('adminStatAlerts')) $('adminStatAlerts').textContent = String(demandWatchCount)

        const overviewMetrics = $('adminOverviewMetrics')
        if (overviewMetrics) {
            const overviewItems = [
                {
                    value: formatCurrencyINR(totalRevenue),
                    label: 'Confirmed revenue',
                    hint: `${formatCompactNumber(confirmedBookings.length)} confirmed bookings currently contribute to revenue.`,
                    tone: 'warning',
                },
                {
                    value: formatPercent(state.bookings.length ? (paidBookings / state.bookings.length) * 100 : 0),
                    label: 'Paid booking rate',
                    hint: `${formatCompactNumber(paidBookings)} paid bookings out of ${formatCompactNumber(state.bookings.length)} tracked bookings.`,
                    tone: 'success',
                },
                {
                    value: formatCompactNumber(activeRoutes),
                    label: 'Active routes',
                    hint: 'Routes that are active and visible across the platform right now.',
                    tone: 'info',
                },
                {
                    value: formatCompactNumber(premiumMembers),
                    label: 'Premium members',
                    hint: 'Passengers currently on silver, gold, or platinum plans.',
                    tone: 'info',
                },
                {
                    value: formatCompactNumber(demandWatchCount),
                    label: 'Demand watch routes',
                    hint: 'Routes crossing forecast or occupancy watch thresholds.',
                    tone: 'warning',
                },
                {
                    value: formatCompactNumber(unresolvedFraud),
                    label: 'Open fraud queue',
                    hint: 'Fraud alerts still waiting for admin review and resolution.',
                    tone: 'danger',
                },
            ]
            overviewMetrics.innerHTML = overviewItems.map((item) => `
                <article class="admin-overview-metric ${escapeHtml(item.tone)}">
                    <strong>${escapeHtml(item.value)}</strong>
                    <span>${escapeHtml(item.label)}</span>
                    <small>${escapeHtml(item.hint)}</small>
                </article>
            `).join('')
        }

        const alerts = []
        state.fraud.alerts.filter((alert) => !alert.is_resolved).slice(0, 3).forEach((alert) => {
            alerts.push({
                title: alert.alert_type.replace(/_/g, ' '),
                message: alert.description || 'Fraud alert requires review.',
                badge: 'Fraud',
                badgeClass: 'danger',
            })
        })
        routeMetrics.filter((route) => route.next7DayAvgDemand >= 70 || route.avgOccupancy >= 80).slice(0, 3).forEach((route) => {
            alerts.push({
                title: `${route.label} demand spike`,
                message: `Avg forecast ${route.next7DayAvgDemand.toFixed(1)} and occupancy ${route.avgOccupancy.toFixed(1)}%.`,
                badge: 'Demand',
                badgeClass: 'warning',
            })
        })
        const alertsContainer = $('adminDashboardAlerts')
        if (alertsContainer) {
            alertsContainer.innerHTML = alerts.length ? alerts.map((alert) => `
                <div class="admin-list-item">
                    <div>
                        <strong>${escapeHtml(alert.title)}</strong>
                        <p>${escapeHtml(alert.message)}</p>
                    </div>
                    <span class="admin-badge ${alert.badgeClass}">${escapeHtml(alert.badge)}</span>
                </div>
            `).join('') : '<div class="admin-empty-state">No critical alerts right now.</div>'
        }

        const dashboardRoutesBody = $('adminDashboardRoutesBody')
        if (dashboardRoutesBody) {
            const topRoutes = routeMetrics.slice(0, 5)
            dashboardRoutesBody.innerHTML = topRoutes.length ? topRoutes.map((route) => `
                <tr data-search="${escapeHtml(route.label.toLowerCase())}">
                    <td><strong>${escapeHtml(route.label)}</strong></td>
                    <td>${escapeHtml(String(route.confirmedBookings || route.demand || 0))}</td>
                    <td>${formatCurrencyINR(route.revenue)}</td>
                    <td><span class="admin-badge info">${formatPercent(route.avgOccupancy || route.next7DayAvgDemand)}</span></td>
                </tr>
            `).join('') : '<tr><td colspan="4" class="admin-empty-state">No route analytics available yet.</td></tr>'
        }

        const recommendationList = normalizeList(state.mlInsights, ['recommendations'])
        const recommendationsContainer = $('adminDashboardRecommendations')
        if (recommendationsContainer) {
            recommendationsContainer.innerHTML = recommendationList.length ? recommendationList.slice(0, 5).map((item) => `
                <div class="admin-list-item">
                    <div>
                        <strong>${escapeHtml(item.message || 'AI recommendation')}</strong>
                        <p>${escapeHtml(item.action || 'Review model output and operational data.')}</p>
                    </div>
                    <span class="admin-badge ${String(item.priority || '').toLowerCase() === 'high' ? 'danger' : 'info'}">${escapeHtml(item.priority || item.type || 'info')}</span>
                </div>
            `).join('') : '<div class="admin-empty-state">No AI recommendations at the moment.</div>'
        }

        const overviewLabels = ['Users', 'Operators', 'Buses', 'Active routes', 'Bookings', 'Open fraud']
        const overviewValues = [
            state.users.length,
            getOperators().length,
            state.buses.length,
            activeRoutes,
            state.bookings.length,
            unresolvedFraud,
        ]
        upsertChart('adminDashboardOverviewChart', 'adminDashboardOverviewChart', {
            type: 'bar',
            data: {
                labels: overviewLabels,
                datasets: [{
                    label: 'Live platform totals',
                    data: overviewValues,
                    backgroundColor: ['#10233f', '#2364d2', '#d84e55', '#18805e', '#f8b84e', '#c0392b'],
                    borderRadius: 14,
                    borderSkipped: false,
                    barThickness: 20,
                    maxBarThickness: 24,
                }],
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                layout: {
                    padding: { top: 8, right: 10, bottom: 6, left: 4 },
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label(context) {
                                return `${context.dataset.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.parsed.x))}`
                            },
                        },
                    },
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0,
                            color: '#5f6f86',
                            font: { weight: '600' },
                        },
                        grid: {
                            color: 'rgba(16, 35, 63, 0.08)',
                        },
                        border: {
                            display: false,
                        },
                    },
                    y: {
                        ticks: {
                            color: '#162337',
                            font: { weight: '700' },
                        },
                        grid: {
                            display: false,
                        },
                        border: {
                            display: false,
                        },
                    },
                },
            },
        })
    }

    function renderUsers() {
        const passengers = getPassengers()
        if ($('adminUsersTotal')) $('adminUsersTotal').textContent = String(passengers.length)
        if ($('adminUsersActive')) $('adminUsersActive').textContent = String(passengers.filter((user) => user.is_active).length)
        if ($('adminUsersVerified')) $('adminUsersVerified').textContent = String(passengers.filter((user) => user.is_verified).length)

        const tableBody = $('adminUsersTableBody')
        if (!tableBody) return
        tableBody.innerHTML = passengers.length ? passengers.map((user) => {
            const riskLabel = user.fraud_alert_count > 2 ? 'High' : user.fraud_alert_count > 0 ? 'Medium' : 'Low'
            const riskClass = riskLabel === 'High' ? 'danger' : riskLabel === 'Medium' ? 'warning' : 'success'
            const searchText = [getFullName(user), user.email, user.phone, user.membership_type].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${escapeHtml(getFullName(user))}</strong><br><small>${escapeHtml(user.username || '')}</small></td>
                    <td>${escapeHtml(user.email || '')}<br><small>${escapeHtml(user.phone || 'No phone')}</small></td>
                    <td><span class="admin-badge info">${escapeHtml(String(user.membership_type || 'regular').toUpperCase())}</span><br><small>${escapeHtml(user.membership_status || 'inactive')}</small></td>
                    <td>${escapeHtml(String(user.bookings_count || 0))}</td>
                    <td><span class="admin-badge ${riskClass}">${riskLabel}</span></td>
                    <td><span class="admin-badge ${user.is_active ? 'success' : 'danger'}">${user.is_active ? 'Active' : 'Suspended'}</span></td>
                    <td>
                        <button class="admin-btn small ${user.is_active ? 'danger' : 'secondary'}" data-action="toggle-user" data-user-id="${escapeHtml(user.id)}" data-next-active="${user.is_active ? 'false' : 'true'}">${user.is_active ? 'Suspend' : 'Activate'}</button>
                    </td>
                </tr>
            `
        }).join('') : '<tr><td colspan="7" class="admin-empty-state">No passengers available.</td></tr>'
    }

    function renderOperators() {
        const operators = getOperators()
        if ($('adminOperatorsTotal')) $('adminOperatorsTotal').textContent = String(operators.length)
        if ($('adminOperatorsVerified')) $('adminOperatorsVerified').textContent = String(operators.filter((user) => user.is_verified).length)
        if ($('adminOperatorsSuspended')) $('adminOperatorsSuspended').textContent = String(operators.filter((user) => !user.is_active).length)

        const tableBody = $('adminOperatorsTableBody')
        if (!tableBody) return
        tableBody.innerHTML = operators.length ? operators.map((user) => {
            const fleet = state.buses.filter((bus) => String(bus.agency?.owner || '').toLowerCase() === String(user.id || '').toLowerCase())
            const fallbackFleet = state.buses.filter((bus) => String(bus.agency?.contact_email || '').toLowerCase() === String(user.email || '').toLowerCase())
            const resolvedFleet = fleet.length ? fleet : fallbackFleet
            const routeCount = new Set(resolvedFleet.map((bus) => routeKey(bus.route))).size
            const searchText = [getFullName(user), user.email, user.phone].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${escapeHtml(getFullName(user))}</strong><br><small>${escapeHtml(user.email || '')}</small></td>
                    <td>${escapeHtml(String(resolvedFleet.length))} buses</td>
                    <td>${escapeHtml(String(routeCount))} routes</td>
                    <td><span class="admin-badge ${user.is_verified ? 'success' : 'warning'}">${user.is_verified ? 'Approved' : 'Pending'}</span></td>
                    <td><span class="admin-badge ${user.is_active ? 'success' : 'danger'}">${user.is_active ? 'Active' : 'Suspended'}</span></td>
                    <td>
                        <div class="admin-inline-actions">
                            <button class="admin-btn small ${user.is_verified ? 'ghost' : 'primary'}" data-action="verify-operator" data-user-id="${escapeHtml(user.id)}" data-next-verified="${user.is_verified ? 'false' : 'true'}">${user.is_verified ? 'Revoke' : 'Approve'}</button>
                            <button class="admin-btn small ${user.is_active ? 'danger' : 'secondary'}" data-action="toggle-user" data-user-id="${escapeHtml(user.id)}" data-next-active="${user.is_active ? 'false' : 'true'}">${user.is_active ? 'Suspend' : 'Activate'}</button>
                        </div>
                    </td>
                </tr>
            `
        }).join('') : '<tr><td colspan="6" class="admin-empty-state">No bus operators found.</td></tr>'
    }

    function renderBuses() {
        if ($('adminBusesTotal')) $('adminBusesTotal').textContent = String(state.buses.length)
        if ($('adminBusesActive')) $('adminBusesActive').textContent = String(state.buses.filter((bus) => bus.is_active !== false).length)
        if ($('adminBusesRoutes')) $('adminBusesRoutes').textContent = String(new Set(state.buses.map((bus) => routeKey(bus.route))).size)
        if ($('adminBusesAmenities')) $('adminBusesAmenities').textContent = String(state.buses.reduce((sum, bus) => sum + normalizeList(bus, ['amenities']).length, 0))

        const tableBody = $('adminBusesTableBody')
        if (!tableBody) return
        tableBody.innerHTML = state.buses.length ? state.buses.map((bus) => {
            const amenities = normalizeList(bus, ['amenities'])
            const charge = bus.per_person_charge || bus.route?.base_fare || '--'
            const searchText = [bus.bus_number, bus.route?.source, bus.route?.destination, bus.agency?.name, amenities.join(' ')].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${escapeHtml(bus.bus_number || 'Bus')}</strong><br><small>${escapeHtml((bus.bus_type || '').replace(/_/g, ' '))}</small></td>
                    <td>${escapeHtml(bus.agency?.name || 'Unknown operator')}</td>
                    <td>${escapeHtml(routeLabel(bus.route?.source, bus.route?.destination))}</td>
                    <td>${escapeHtml(String(bus.total_seats || 0))}</td>
                    <td>${typeof charge === 'string' && charge === '--' ? '--' : formatCurrencyINR(charge)}</td>
                    <td>${escapeHtml(amenities.slice(0, 3).join(', ') || 'No amenities')}</td>
                    <td><button class="admin-btn small ghost" data-action="inspect-bus" data-bus-id="${escapeHtml(bus.id)}">Inspect seats</button></td>
                </tr>
            `
        }).join('') : '<tr><td colspan="7" class="admin-empty-state">No buses registered yet.</td></tr>'
    }

    function renderRoutes() {
        const routeMetrics = getRouteMetrics()
        const topRoute = routeMetrics[0]
        if ($('adminRoutesTotal')) $('adminRoutesTotal').textContent = String(state.routes.length || routeMetrics.length)
        if ($('adminRoutesActive')) $('adminRoutesActive').textContent = String(routeMetrics.filter((route) => route.isActive).length)
        if ($('adminRoutesDemandLeader')) $('adminRoutesDemandLeader').textContent = topRoute ? topRoute.label : '--'
        const averageFare = routeMetrics.length ? routeMetrics.reduce((sum, route) => sum + route.baseFare, 0) / routeMetrics.length : 0
        if ($('adminRoutesAvgFare')) $('adminRoutesAvgFare').textContent = formatCurrencyINR(averageFare)

        const tableBody = $('adminRoutesTableBody')
        if (tableBody) {
            tableBody.innerHTML = routeMetrics.length ? routeMetrics.map((route) => `
                <tr data-search="${escapeHtml(`${route.label} ${route.operator}`.toLowerCase())}">
                    <td><strong>${escapeHtml(route.label)}</strong><br><small>${escapeHtml(route.isActive ? 'Active' : 'Inactive')}</small></td>
                    <td>${escapeHtml(route.operator || 'Shared')}</td>
                    <td>${formatCurrencyINR(route.baseFare)}</td>
                    <td>${escapeHtml(String(route.busCount))}</td>
                    <td>${escapeHtml(String(route.demand || route.confirmedBookings || 0))}</td>
                    <td>${formatCurrencyINR(route.revenue)}</td>
                </tr>
            `).join('') : '<tr><td colspan="6" class="admin-empty-state">No routes available.</td></tr>'
        }

        upsertChart('adminRoutesRevenueChart', 'adminRoutesRevenueChart', {
            type: 'bar',
            data: {
                labels: routeMetrics.slice(0, 6).map((route) => formatRouteChartLabel(route.label)),
                datasets: [{
                    label: 'Revenue',
                    data: routeMetrics.slice(0, 6).map((route) => route.revenue),
                    backgroundColor: '#d84e55',
                    borderRadius: 12,
                    borderSkipped: false,
                    barThickness: 18,
                    maxBarThickness: 22,
                }],
            },
            options: buildCartesianChartOptions({
                indexAxis: 'y',
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Revenue: ${formatCurrencyINR(context.parsed.x)}`),
                },
            }, {
                x: {
                    ticks: {
                        color: CHART_COLORS.muted,
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
                y: {
                    grid: {
                        display: false,
                    },
                },
            }),
        })
    }

    function renderBookings() {
        const bookings = state.bookings
        if ($('adminBookingsTotal')) $('adminBookingsTotal').textContent = String(bookings.length)
        if ($('adminBookingsConfirmed')) $('adminBookingsConfirmed').textContent = String(bookings.filter((booking) => booking.booking_status === 'confirmed').length)
        if ($('adminBookingsCancelled')) $('adminBookingsCancelled').textContent = String(bookings.filter((booking) => booking.booking_status === 'cancelled').length)
        if ($('adminBookingsPaid')) $('adminBookingsPaid').textContent = String(bookings.filter((booking) => booking.payment_status === 'paid').length)

        const tableBody = $('adminBookingsTableBody')
        if (!tableBody) return
        tableBody.innerHTML = bookings.length ? bookings.slice(0, 50).map((booking) => {
            const route = booking.schedule?.bus?.route || {}
            const searchText = [booking.booking_reference, booking.passenger_name, booking.passenger_email, route.source, route.destination].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${escapeHtml(booking.booking_reference || 'Booking')}</strong><br><small>${escapeHtml(booking.cancellation_reference || '')}</small></td>
                    <td>${escapeHtml(booking.passenger_name || getFullName(booking.user))}<br><small>${escapeHtml(booking.passenger_email || '')}</small></td>
                    <td>${escapeHtml(routeLabel(route.source, route.destination))}</td>
                    <td>${escapeHtml(formatDateTime(booking.schedule?.departure_time))}</td>
                    <td><span class="admin-badge ${booking.booking_status === 'confirmed' ? 'success' : 'warning'}">${escapeHtml(booking.booking_status || 'unknown')}</span></td>
                    <td><span class="admin-badge ${booking.payment_status === 'paid' ? 'success' : 'warning'}">${escapeHtml(booking.payment_status || 'pending')}</span></td>
                    <td>${formatCurrencyINR(booking.final_price)}</td>
                </tr>
            `
        }).join('') : '<tr><td colspan="7" class="admin-empty-state">No bookings yet.</td></tr>'
    }

    function renderRevenue() {
        const routeMetrics = getRouteMetrics()
        const dailyRevenue = getRevenueByDay()
        const totalRevenue = getConfirmedBookings().reduce((sum, booking) => sum + asNumber(booking.final_price), 0)
        const todayKey = new Date().toISOString().slice(0, 10)
        const dailyRevenueToday = dailyRevenue.find((entry) => entry.date === todayKey)?.total || 0
        const monthPrefix = todayKey.slice(0, 7)
        const monthlyRevenue = dailyRevenue.filter((entry) => entry.date.startsWith(monthPrefix)).reduce((sum, entry) => sum + entry.total, 0)
        const topRoute = routeMetrics[0]

        if ($('adminRevenueTotal')) $('adminRevenueTotal').textContent = formatCurrencyINR(totalRevenue)
        if ($('adminRevenueMonthly')) $('adminRevenueMonthly').textContent = formatCurrencyINR(monthlyRevenue)
        if ($('adminRevenueDaily')) $('adminRevenueDaily').textContent = formatCurrencyINR(dailyRevenueToday)
        if ($('adminRevenueTopRoute')) $('adminRevenueTopRoute').textContent = topRoute ? topRoute.label : '--'

        const routeTable = $('adminRevenueRouteTableBody')
        if (routeTable) {
            routeTable.innerHTML = routeMetrics.length ? routeMetrics.slice(0, 12).map((route) => `
                <tr data-search="${escapeHtml(route.label.toLowerCase())}">
                    <td><strong>${escapeHtml(route.label)}</strong></td>
                    <td>${escapeHtml(String(route.confirmedBookings || route.demand || 0))}</td>
                    <td>${formatCurrencyINR(route.revenue)}</td>
                    <td>${formatCurrencyINR(route.baseFareTotal)}</td>
                    <td>${formatCurrencyINR(route.revenue - route.baseFareTotal)}</td>
                </tr>
            `).join('') : '<tr><td colspan="5" class="admin-empty-state">No route revenue available.</td></tr>'
        }

        upsertChart('adminRevenueDailyChart', 'adminRevenueDailyChart', {
            type: 'line',
            data: {
                labels: dailyRevenue.map((item) => item.date),
                datasets: [{
                    label: 'Revenue',
                    data: dailyRevenue.map((item) => item.total),
                    borderColor: '#2364d2',
                    backgroundColor: 'rgba(35, 100, 210, 0.15)',
                    tension: 0.35,
                    fill: true,
                    pointRadius: 3,
                    pointHoverRadius: 5,
                }],
            },
            options: buildCartesianChartOptions({
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Revenue: ${formatCurrencyINR(context.parsed.y)}`),
                },
            }, {
                x: {
                    grid: {
                        display: false,
                    },
                    ticks: {
                        maxRotation: 0,
                        minRotation: 0,
                        color: CHART_COLORS.muted,
                    },
                },
                y: {
                    ticks: {
                        color: CHART_COLORS.muted,
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
            }),
        })

        upsertChart('adminRevenueRouteChart', 'adminRevenueRouteChart', {
            type: 'bar',
            data: {
                labels: routeMetrics.slice(0, 6).map((route) => formatRouteChartLabel(route.label)),
                datasets: [{
                    label: 'Revenue',
                    data: routeMetrics.slice(0, 6).map((route) => route.revenue),
                    backgroundColor: '#18805e',
                    borderRadius: 12,
                    borderSkipped: false,
                    barThickness: 18,
                    maxBarThickness: 22,
                }],
            },
            options: buildCartesianChartOptions({
                indexAxis: 'y',
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Revenue: ${formatCurrencyINR(context.parsed.x)}`),
                },
            }, {
                x: {
                    ticks: {
                        color: CHART_COLORS.muted,
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
                y: {
                    grid: {
                        display: false,
                    },
                },
            }),
        })
    }

    function renderDemandForecast() {
        const routeMetrics = getRouteMetrics()
        const routeForecasts = normalizeList(state.analytics?.seasonal_forecast, ['top_route_forecasts'])
        const occupancyHeatmap = normalizeList(state.analytics, ['occupancy_heatmap'])
        const highDemandCount = routeMetrics.filter((route) => route.next7DayAvgDemand >= 70 || route.avgOccupancy >= 80).length
        const peakRoute = routeMetrics.slice().sort((left, right) => right.next7DayAvgDemand - left.next7DayAvgDemand)[0]
        const averageOccupancy = occupancyHeatmap.length
            ? occupancyHeatmap.reduce((sum, item) => sum + asNumber(item.avg_occupancy), 0) / occupancyHeatmap.length
            : 0

        if ($('adminDemandRoutes')) $('adminDemandRoutes').textContent = String(routeForecasts.length || routeMetrics.length)
        if ($('adminDemandPeakRoute')) $('adminDemandPeakRoute').textContent = peakRoute ? peakRoute.label : '--'
        if ($('adminDemandHighRoutes')) $('adminDemandHighRoutes').textContent = String(highDemandCount)
        if ($('adminDemandAvgOccupancy')) $('adminDemandAvgOccupancy').textContent = formatPercent(averageOccupancy)

        const trendEntries = Object.entries(state.analytics?.demand_trends || {})
        const labels = trendEntries[0]?.[1]?.map((point) => point.date) || []
        upsertChart('adminDemandTrendChart', 'adminDemandTrendChart', {
            type: 'line',
            data: {
                labels,
                datasets: trendEntries.slice(0, 3).map((entry, index) => ({
                    label: entry[0],
                    data: entry[1].map((point) => asNumber(point.predicted_demand)),
                    borderColor: ['#d84e55', '#2364d2', '#18805e'][index] || '#10233f',
                    backgroundColor: 'transparent',
                    tension: 0.35,
                    pointRadius: 3,
                    pointHoverRadius: 5,
                })),
            },
            options: buildCartesianChartOptions({
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.dataset.label}: ${asNumber(context.parsed.y).toFixed(1)} demand`),
                },
            }, {
                x: {
                    grid: {
                        display: false,
                    },
                    ticks: {
                        maxRotation: 0,
                        minRotation: 0,
                        color: CHART_COLORS.muted,
                    },
                },
                y: {
                    ticks: {
                        color: CHART_COLORS.muted,
                    },
                },
            }),
        })

        upsertChart('adminDemandOccupancyChart', 'adminDemandOccupancyChart', {
            type: 'bar',
            data: {
                labels: occupancyHeatmap.map((item) => formatRouteChartLabel(item.route)),
                datasets: [{
                    label: 'Avg occupancy',
                    data: occupancyHeatmap.map((item) => asNumber(item.avg_occupancy)),
                    backgroundColor: '#f8b84e',
                    borderRadius: 12,
                    borderSkipped: false,
                    barThickness: 18,
                    maxBarThickness: 22,
                }],
            },
            options: buildCartesianChartOptions({
                indexAxis: 'y',
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Average occupancy: ${formatPercent(context.parsed.x)}`),
                },
            }, {
                x: {
                    max: 100,
                    ticks: {
                        color: CHART_COLORS.muted,
                        callback(value) {
                            return `${value}%`
                        },
                    },
                },
                y: {
                    grid: {
                        display: false,
                    },
                },
            }),
        })

        const tableBody = $('adminDemandTableBody')
        if (tableBody) {
            tableBody.innerHTML = routeMetrics.length ? routeMetrics.slice(0, 12).map((route) => `
                <tr data-search="${escapeHtml(route.label.toLowerCase())}">
                    <td><strong>${escapeHtml(route.label)}</strong></td>
                    <td>${escapeHtml(String(route.demand || route.confirmedBookings || 0))}</td>
                    <td>${escapeHtml(route.next7DayAvgDemand ? route.next7DayAvgDemand.toFixed(1) : '0.0')}</td>
                    <td>${escapeHtml(route.peakForecastDay === '--' ? '--' : formatDateOnly(route.peakForecastDay))}</td>
                    <td>${formatPercent(route.avgOccupancy)}</td>
                </tr>
            `).join('') : '<tr><td colspan="5" class="admin-empty-state">No demand forecasts available.</td></tr>'
        }
    }

    function renderPricing() {
        const bookings = getConfirmedBookings().slice(0, 20)
        const optimizedRevenue = bookings.reduce((sum, booking) => sum + asNumber(booking.final_price), 0)
        const baseRevenue = bookings.reduce((sum, booking) => sum + asNumber(booking.base_fare), 0)
        const averageDelta = baseRevenue ? ((optimizedRevenue - baseRevenue) / baseRevenue) * 100 : 0
        const mlHealth = asNumber(state.mlDashboard?.model_health?.overall_health_score || state.stats?.ml_accuracy)

        if ($('adminPricingOptimizedRevenue')) $('adminPricingOptimizedRevenue').textContent = formatCurrencyINR(optimizedRevenue)
        if ($('adminPricingBaseRevenue')) $('adminPricingBaseRevenue').textContent = formatCurrencyINR(baseRevenue)
        if ($('adminPricingAverageDelta')) $('adminPricingAverageDelta').textContent = formatPercent(averageDelta)
        if ($('adminPricingMlHealth')) $('adminPricingMlHealth').textContent = formatPercent(mlHealth)

        const tableBody = $('adminPricingTableBody')
        if (tableBody) {
            tableBody.innerHTML = bookings.length ? bookings.map((booking) => {
                const route = booking.schedule?.bus?.route || {}
                const delta = asNumber(booking.final_price) - asNumber(booking.base_fare)
                return `
                    <tr data-search="${escapeHtml(`${booking.booking_reference} ${route.source} ${route.destination}`.toLowerCase())}">
                        <td><strong>${escapeHtml(booking.booking_reference || 'Booking')}</strong></td>
                        <td>${escapeHtml(routeLabel(route.source, route.destination))}</td>
                        <td>${formatCurrencyINR(booking.base_fare)}</td>
                        <td>${formatCurrencyINR(booking.dynamic_price)}</td>
                        <td>${formatCurrencyINR(booking.final_price)}</td>
                        <td><span class="admin-badge ${delta > 0 ? 'danger' : delta < 0 ? 'success' : 'info'}">${formatCurrencyINR(delta)}</span></td>
                    </tr>
                `
            }).join('') : '<tr><td colspan="6" class="admin-empty-state">No pricing adjustments available.</td></tr>'
        }

        const recommendationList = normalizeList(state.mlInsights, ['recommendations'])
        const recommendationContainer = $('adminPricingRecommendations')
        if (recommendationContainer) {
            recommendationContainer.innerHTML = recommendationList.length ? recommendationList.map((item) => `
                <div class="admin-list-item">
                    <div>
                        <strong>${escapeHtml(item.message || 'Recommendation')}</strong>
                        <p>${escapeHtml(item.action || 'Review the ML metrics and recent booking data.')}</p>
                    </div>
                    <span class="admin-badge ${String(item.priority || '').toLowerCase() === 'high' ? 'danger' : 'info'}">${escapeHtml(item.priority || 'info')}</span>
                </div>
            `).join('') : '<div class="admin-empty-state">No pricing recommendations available.</div>'
        }

        upsertChart('adminPricingComparisonChart', 'adminPricingComparisonChart', {
            type: 'bar',
            data: {
                labels: bookings.map((booking) => booking.booking_reference?.slice(-6) || 'Booking'),
                datasets: [
                    {
                        label: 'Base fare',
                        data: bookings.map((booking) => asNumber(booking.base_fare)),
                        backgroundColor: '#10233f',
                        borderRadius: 10,
                        borderSkipped: false,
                        barThickness: 14,
                        maxBarThickness: 18,
                    },
                    {
                        label: 'Final fare',
                        data: bookings.map((booking) => asNumber(booking.final_price)),
                        backgroundColor: '#d84e55',
                        borderRadius: 10,
                        borderSkipped: false,
                        barThickness: 14,
                        maxBarThickness: 18,
                    },
                ],
            },
            options: buildCartesianChartOptions({
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.dataset.label}: ${formatCurrencyINR(context.parsed.y)}`),
                },
            }, {
                x: {
                    grid: {
                        display: false,
                    },
                    ticks: {
                        color: CHART_COLORS.muted,
                        maxRotation: 0,
                        minRotation: 0,
                    },
                },
                y: {
                    ticks: {
                        color: CHART_COLORS.muted,
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
            }),
        })

        const priceStats = state.mlDashboard?.performance_stats?.price_prediction || {}
        const fraudStats = state.mlDashboard?.performance_stats?.fraud_detection || {}
        upsertChart('adminPricingPerformanceChart', 'adminPricingPerformanceChart', {
            type: 'radar',
            data: {
                labels: ['Price success', 'Fraud success', 'Price latency', 'Fraud latency'],
                datasets: [{
                    label: 'ML performance',
                    data: [
                        asNumber(priceStats.success_rate),
                        asNumber(fraudStats.success_rate),
                        Math.max(100 - asNumber(priceStats.avg_execution_time_ms) / 10, 0),
                        Math.max(100 - asNumber(fraudStats.avg_execution_time_ms) / 10, 0),
                    ],
                    borderColor: '#2364d2',
                    backgroundColor: 'rgba(35, 100, 210, 0.16)',
                    pointBackgroundColor: '#2364d2',
                    pointBorderColor: '#ffffff',
                    pointHoverRadius: 5,
                }],
            },
            options: buildChartOptions({
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${asNumber(context.raw).toFixed(1)}`),
                },
                scales: {
                    r: {
                        beginAtZero: true,
                        max: 100,
                        angleLines: {
                            color: CHART_COLORS.grid,
                        },
                        grid: {
                            color: CHART_COLORS.grid,
                        },
                        pointLabels: {
                            color: CHART_COLORS.text,
                            font: {
                                family: CHART_FONT_FAMILY,
                                size: 12,
                                weight: '700',
                            },
                        },
                        ticks: {
                            backdropColor: 'transparent',
                            color: CHART_COLORS.muted,
                            stepSize: 20,
                            font: {
                                family: CHART_FONT_FAMILY,
                                size: 11,
                                weight: '600',
                            },
                        },
                    },
                },
            }),
        })
    }

    function renderFraud() {
        const alerts = state.fraud.alerts
        const summary = state.fraud.summary || {}
        const openAlerts = alerts.filter((alert) => !alert.is_resolved)
        const criticalAlerts = alerts.filter((alert) => ['critical', 'high'].includes(String(alert.severity || '').toLowerCase()))
        if ($('adminFraudTotal')) $('adminFraudTotal').textContent = String(alerts.length)
        if ($('adminFraudOpen')) $('adminFraudOpen').textContent = String(openAlerts.length)
        if ($('adminFraudCritical')) $('adminFraudCritical').textContent = String(criticalAlerts.length)
        if ($('adminFraudResolutionRate')) $('adminFraudResolutionRate').textContent = formatPercent(summary.resolution_rate)

        const insightList = $('adminFraudInsightList')
        if (insightList) {
            const severityDistribution = summary.severity_distribution || {}
            const typeDistribution = summary.type_distribution || {}
            const items = [
                { title: 'Average risk score', message: `${asNumber(summary.average_risk_score).toFixed(1)} / 100`, badge: 'Score', badgeClass: 'warning' },
                { title: 'Critical + high alerts', message: `${asNumber(severityDistribution.critical) + asNumber(severityDistribution.high)} flagged cases`, badge: 'Severity', badgeClass: 'danger' },
                { title: 'Most frequent signal', message: Object.entries(typeDistribution).sort((a, b) => b[1] - a[1])[0]?.[0]?.replace(/_/g, ' ') || 'No alerts', badge: 'Pattern', badgeClass: 'info' },
            ]
            insightList.innerHTML = items.map((item) => `
                <div class="admin-list-item">
                    <div>
                        <strong>${escapeHtml(item.title)}</strong>
                        <p>${escapeHtml(item.message)}</p>
                    </div>
                    <span class="admin-badge ${item.badgeClass}">${escapeHtml(item.badge)}</span>
                </div>
            `).join('')
        }

        const tableBody = $('adminFraudTableBody')
        if (!tableBody) return
        tableBody.innerHTML = alerts.length ? alerts.slice(0, 30).map((alert) => `
            <tr data-search="${escapeHtml(`${alert.alert_type} ${alert.user_email} ${alert.description}`.toLowerCase())}">
                <td><span class="admin-badge danger">${escapeHtml(String(alert.alert_type || '').replace(/_/g, ' '))}</span></td>
                <td>${escapeHtml(alert.user_email || 'Unknown')}</td>
                <td><span class="admin-badge ${String(alert.severity || '').toLowerCase() === 'critical' ? 'danger' : 'warning'}">${escapeHtml(`${alert.severity || 'medium'} (${asNumber(alert.risk_score).toFixed(0)})`)}</span></td>
                <td>${escapeHtml(alert.description || '')}</td>
                <td>${escapeHtml(formatDateTime(alert.created_at))}</td>
                <td>${alert.is_resolved ? '<span class="admin-badge success">Resolved</span>' : `<button class="admin-btn small primary" data-action="resolve-fraud" data-alert-id="${escapeHtml(alert.id)}">Resolve</button>`}</td>
            </tr>
        `).join('') : '<tr><td colspan="6" class="admin-empty-state">No fraud alerts in the selected window.</td></tr>'
    }

    function renderNotifications() {
        if ($('adminNotificationsTotal')) $('adminNotificationsTotal').textContent = String(state.notifications.length)
        if ($('adminNotificationsUnread')) $('adminNotificationsUnread').textContent = String(state.notifications.filter((notification) => !notification.is_read).length)
        if ($('adminNotificationsPriceDrop')) $('adminNotificationsPriceDrop').textContent = String(state.notifications.filter((notification) => notification.notification_type === 'price_drop').length)
        if ($('adminNotificationsLocation')) $('adminNotificationsLocation').textContent = String(state.notifications.filter((notification) => notification.notification_type === 'location_reminder').length)

        const tableBody = $('adminNotificationsTableBody')
        if (!tableBody) return
        tableBody.innerHTML = state.notifications.length ? state.notifications.slice(0, 40).map((notification) => `
            <tr data-search="${escapeHtml(`${notification.title} ${notification.message} ${notification.user_email}`.toLowerCase())}">
                <td><strong>${escapeHtml(notification.title || 'Notification')}</strong><br><small>${escapeHtml(notification.message || '')}</small></td>
                <td><span class="admin-badge info">${escapeHtml(String(notification.notification_type || '').replace(/_/g, ' '))}</span></td>
                <td>${escapeHtml(notification.user_name || notification.user_email || 'Unknown')}</td>
                <td><span class="admin-badge ${notification.is_read ? 'success' : 'warning'}">${notification.is_read ? 'Read' : 'Unread'}</span></td>
                <td>${escapeHtml(formatDateTime(notification.created_at))}</td>
            </tr>
        `).join('') : '<tr><td colspan="5" class="admin-empty-state">No notifications have been sent yet.</td></tr>'
    }

    function renderMembership() {
        const distribution = getMembershipDistribution()
        const premiumCount = asNumber(distribution.silver) + asNumber(distribution.gold) + asNumber(distribution.platinum)
        const loyaltyTotal = getPassengers().reduce((sum, user) => sum + asNumber(user.loyalty_points), 0)

        if ($('adminMembershipPremium')) $('adminMembershipPremium').textContent = String(premiumCount)
        if ($('adminMembershipGold')) $('adminMembershipGold').textContent = String(distribution.gold || 0)
        if ($('adminMembershipSilver')) $('adminMembershipSilver').textContent = String(distribution.silver || 0)
        if ($('adminMembershipLoyalty')) $('adminMembershipLoyalty').textContent = String(loyaltyTotal)

        const summary = $('adminMembershipPlanSummary')
        if (summary) {
            summary.innerHTML = MEMBERSHIP_OPTIONS.map((plan) => `
                <div class="admin-list-item">
                    <div>
                        <strong>${escapeHtml(plan.toUpperCase())}</strong>
                        <p>${escapeHtml(String(distribution[plan] || 0))} users currently on this plan.</p>
                    </div>
                    <span class="admin-badge ${plan === 'regular' ? 'info' : plan === 'silver' ? 'warning' : 'success'}">${escapeHtml(String(distribution[plan] || 0))}</span>
                </div>
            `).join('')
        }

        const passengers = getPassengers().slice().sort((left, right) => asNumber(right.loyalty_points) - asNumber(left.loyalty_points))
        const tableBody = $('adminMembershipTableBody')
        if (tableBody) {
            tableBody.innerHTML = passengers.length ? passengers.slice(0, 40).map((user) => `
                <tr data-search="${escapeHtml(`${getFullName(user)} ${user.email} ${user.membership_type}`.toLowerCase())}">
                    <td><strong>${escapeHtml(getFullName(user))}</strong><br><small>${escapeHtml(user.email || '')}</small></td>
                    <td><span class="admin-badge info">${escapeHtml(String(user.membership_type || 'regular').toUpperCase())}</span></td>
                    <td>${escapeHtml(String(user.loyalty_points || 0))}</td>
                    <td><span class="admin-badge ${user.is_active ? 'success' : 'danger'}">${escapeHtml(user.membership_status || (user.is_active ? 'active' : 'inactive'))}</span></td>
                    <td>${escapeHtml(formatDateOnly(user.date_joined))}</td>
                    <td>
                        <div class="admin-inline-actions">
                            <select class="admin-select admin-membership-select" id="membership-select-${escapeHtml(user.id)}">
                                ${MEMBERSHIP_OPTIONS.map((plan) => `<option value="${escapeHtml(plan)}" ${plan === String(user.membership_type || 'regular').toLowerCase() ? 'selected' : ''}>${escapeHtml(plan.toUpperCase())}</option>`).join('')}
                            </select>
                            <button class="admin-btn small primary" data-action="save-membership" data-user-id="${escapeHtml(user.id)}">Update</button>
                        </div>
                    </td>
                </tr>
            `).join('') : '<tr><td colspan="6" class="admin-empty-state">No membership data available.</td></tr>'
        }

        upsertChart('adminMembershipChart', 'adminMembershipChart', {
            type: 'doughnut',
            data: {
                labels: MEMBERSHIP_OPTIONS.map((plan) => plan.toUpperCase()),
                datasets: [{
                    data: MEMBERSHIP_OPTIONS.map((plan) => distribution[plan] || 0),
                    backgroundColor: ['#10233f', '#f8b84e', '#d84e55', '#18805e'],
                    borderColor: '#ffffff',
                    borderWidth: 4,
                    hoverOffset: 8,
                }],
            },
            options: buildChartOptions({
                cutout: '62%',
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.raw))} users`),
                },
            }),
        })
    }

    function buildReportCsv(report) {
        if (!report) return ''
        const lines = [
            ['Report Period', report.period_label || periodLabel(state.reportPeriod)],
            ['Date Range', report.range?.label || '--'],
            ['Generated At', formatDateTime(report.generated_at)],
            ['Digital Signature', 'SmartBus Admin Console'],
            [],
            ['Executive Summary'],
            ['Metric', 'Value'],
            ['Booked Seats', report.summary?.total_booked_seats],
            ['Completed Trips', report.summary?.completed_trips],
            ['New Passengers', report.executive_summary?.user_growth?.new_passengers],
            ['New Operators', report.executive_summary?.user_growth?.new_operators],
            ['Conversion Rate', report.summary?.conversion_rate],
            ['Refund Total', report.summary?.refund_total],
            [],
            ['Summary'],
            ['Metric', 'Value'],
        ]

        const summary = report.summary || {}
        const summaryRows = [
            ['Total Passengers', summary.platform_users],
            ['Bus Operators', summary.bus_operators],
            ['Active Buses', summary.active_buses],
            ['Active Routes', summary.active_routes],
            ['Confirmed Bookings', summary.confirmed_bookings],
            ['Cancelled Bookings', summary.cancelled_bookings],
            ['Revenue Generated', summary.revenue_total],
            ['Base Revenue Total', summary.base_revenue_total],
            ['AI Pricing Delta', summary.pricing_delta],
            ['AI Pricing Delta %', summary.pricing_delta_pct],
            ['Average Ticket Price', summary.avg_ticket_price],
            ['Average Occupancy', summary.avg_occupancy],
            ['Successful Payments', summary.successful_payments],
            ['Failed Payments', summary.failed_payments],
            ['Payment Volume', summary.payment_volume],
            ['Notifications Sent', summary.notifications_sent],
            ['Fraud Alerts', summary.fraud_alerts],
            ['Premium Memberships', summary.premium_memberships],
            ['ML Accuracy', summary.ml_accuracy],
        ]
        summaryRows.forEach((row) => lines.push(row))

        lines.push([])
        lines.push(['Payment Breakdown'])
        lines.push(['Method', 'Count', 'Amount', 'Share'])
        ;((report.financials || {}).payment_breakdown || []).forEach((item) => {
            lines.push([item.label, item.count, item.amount, item.share])
        })

        lines.push([])
        lines.push(['Agency Earnings'])
        lines.push(['Agency', 'Bookings', 'Revenue', 'Avg Booking Value'])
        ;((report.financials || {}).agency_earnings || []).forEach((item) => {
            lines.push([item.name, item.bookings, item.revenue, item.avg_booking_value])
        })

        lines.push([])
        lines.push(['Route Performance'])
        lines.push(['Route', 'Bookings', 'Confirmed', 'Cancelled', 'Revenue', 'Base Fare', 'AI Delta', 'Avg Fare', 'Occupancy'])
        ;(report.route_details || report.top_routes || []).forEach((route) => {
            lines.push([
                route.route,
                route.bookings,
                route.confirmed_bookings,
                route.cancelled_bookings,
                route.revenue,
                route.base_revenue,
                route.ai_delta,
                route.avg_fare,
                route.occupancy_rate,
            ])
        })

        lines.push([])
        lines.push(['Top Routes By Volume'])
        lines.push(['Route', 'Confirmed Bookings', 'Total Bookings', 'Revenue'])
        ;(((report.route_inventory || {}).top_routes_by_volume) || []).forEach((item) => {
            lines.push([item.route, item.confirmed_bookings, item.bookings, item.revenue])
        })

        lines.push([])
        lines.push(['Underperforming Routes'])
        lines.push(['Route', 'Occupancy', 'Confirmed Bookings', 'Revenue'])
        ;(((report.route_inventory || {}).underperforming_routes) || []).forEach((item) => {
            lines.push([item.route, item.occupancy_rate, item.confirmed_bookings, item.revenue])
        })

        lines.push([])
        lines.push(['Occupancy Heatmap'])
        lines.push(['Time Slot', 'Average Occupancy', 'Schedules'])
        ;(((report.route_inventory || {}).occupancy_heatmap) || []).forEach((item) => {
            lines.push([item.label, item.avg_occupancy, item.schedule_count])
        })

        lines.push([])
        lines.push(['Peak Travel Days'])
        lines.push(['Day', 'Bookings', 'Revenue'])
        ;(((report.route_inventory || {}).peak_travel_days) || []).forEach((item) => {
            lines.push([item.day, item.bookings, item.revenue])
        })

        lines.push([])
        lines.push(['Demand Forecast Accuracy'])
        lines.push(['Route', 'Travel Date', 'Predicted Demand', 'Actual Booked', 'Predicted Occupancy', 'Actual Occupancy', 'Accuracy'])
        ;((((report.ai_insights || {}).demand_forecast_accuracy || {}).rows) || []).forEach((item) => {
            lines.push([item.route, item.travel_date, item.predicted_demand, item.actual_booked, item.predicted_occupancy, item.actual_occupancy, item.accuracy])
        })

        lines.push([])
        lines.push(['Punctuality Appendix'])
        lines.push(['Agency', 'Avg Delay Minutes', 'Stop Updates'])
        ;((((report.operational_metrics || {}).punctuality || {}).agency_breakdown) || []).forEach((item) => {
            lines.push([item.agency, item.avg_delay_minutes, item.stop_updates])
        })

        lines.push([])
        lines.push(['Amenities Popularity'])
        lines.push(['Amenity', 'Count', 'Share'])
        ;((((report.operational_metrics || {}).amenities_popularity || {}).items) || []).forEach((item) => {
            lines.push([item.amenity, item.count, item.share])
        })

        lines.push([])
        lines.push(['Trend Series'])
        lines.push(['Bucket', 'Bookings', 'Confirmed', 'Cancelled', 'Revenue', 'Base Revenue', 'Notifications', 'Fraud Alerts'])
        ;(report.series || []).forEach((entry) => {
            lines.push([
                entry.label,
                entry.bookings,
                entry.confirmed,
                entry.cancelled,
                entry.revenue,
                entry.base_revenue,
                entry.notifications,
                entry.fraud_alerts,
            ])
        })

        return lines
            .map((row) => row.map((value) => `"${String(value ?? '').replace(/"/g, '""')}"`).join(','))
            .join('\n')
    }

    function downloadReportCsv() {
        if (!state.report) {
            addAlert('Report data is still loading.', 'warning')
            return
        }
        const filename = `smartbus-admin-${safeFileLabel(state.report.period || state.reportPeriod)}-report.csv`
        downloadFile(filename, buildReportCsv(state.report), 'text/csv;charset=utf-8;')
    }

    function downloadReportJson() {
        if (!state.report) {
            addAlert('Report data is still loading.', 'warning')
            return
        }
        const filename = `smartbus-admin-${safeFileLabel(state.report.period || state.reportPeriod)}-report.json`
        downloadFile(filename, JSON.stringify(state.report, null, 2), 'application/json;charset=utf-8;')
    }

    function printReportPdf() {
        if (!state.report) {
            addAlert('Generate the report first before exporting PDF.', 'warning')
            return
        }

        const previousTitle = document.title
        const nextTitle = `smartbus-admin-${safeFileLabel(state.report.period || state.reportPeriod)}-report`
        const cleanup = () => {
            document.body.classList.remove('admin-report-print')
            document.title = previousTitle
            window.removeEventListener('afterprint', cleanup)
        }

        document.body.classList.add('admin-report-print')
        document.title = nextTitle
        window.addEventListener('afterprint', cleanup)
        window.print()
        window.setTimeout(cleanup, 1200)
    }

    async function loadReportData(period = state.reportPeriod, { silent = false } = {}) {
        state.reportPeriod = period || 'monthly'
        
        const initial = $('adminReportInitialState')
        const loading = $('adminReportLoadingState')
        const detailed = $('adminReportDetailedView')
        const actions = $('adminReportDownloadActions')

        if (!silent) {
            if (initial) initial.style.display = 'none'
            if (loading) loading.style.display = 'block'
            if (detailed) detailed.style.display = 'none'
            if (actions) actions.style.display = 'none'
        }

        try {
            const report = await api.getAdminReport(state.reportPeriod)
            state.report = report
            
            if ($('adminReportPeriod')) {
                $('adminReportPeriod').value = state.report.period || state.reportPeriod
            }
            
            renderReports()
            
            if (!silent) {
                if (loading) loading.style.display = 'none'
                if (detailed) detailed.style.display = 'block'
                if (actions) actions.style.display = 'flex'
                addAlert(`${periodLabel(state.report.period || state.reportPeriod)} report generated successfully.`, 'success')
            }
        } catch (error) {
            console.error('Failed to load report:', error)
            if (loading) loading.style.display = 'none'
            if (initial) initial.style.display = 'block'
            addAlert('Failed to generate report. Please try again.', 'danger')
        }
    }

    async function triggerServerDownload(format) {
        if (format === 'json') {
            downloadReportJson()
            return
        }

        if (!state.report) {
            addAlert('Generate the report first before exporting.', 'warning')
            return
        }

        if (format === 'csv') {
            // Generate CSV entirely client-side from in-memory report data
            const csvContent = buildReportCsv(state.report)
            const period = safeFileLabel(state.report.period || state.reportPeriod)
            const date = new Date().toISOString().slice(0, 10)
            downloadFile(`smartbus-admin-${period}-report-${date}.csv`, csvContent, 'text/csv;charset=utf-8;')
            addAlert('CSV report downloaded successfully.', 'success')
            return
        }

        if (format === 'pdf') {
            // Use browser print-to-PDF (same as existing printReportPdf)
            printReportPdf()
            return
        }
    }

    function renderReports() {
        const report = state.report
        const initial = $('adminReportInitialState')
        const loading = $('adminReportLoadingState')
        const detailed = $('adminReportDetailedView')
        const actions = $('adminReportDownloadActions')
        
        const meta = $('adminReportMeta')
        const signature = $('adminReportSignature')
        const highlights = $('adminReportHighlights')
        const snapshot = $('adminReportSnapshot')
        const routeTable = $('adminReportRoutesTableBody')
        const occupancyHeatmap = $('adminReportOccupancyHeatmap')
        const demandAccuracy = $('adminReportDemandAccuracy')
        const fraudSafety = $('adminReportFraudSafety')
        const operationalMetrics = $('adminReportOperationalMetrics')
        const topVolumeTable = $('adminReportTopVolumeTableBody')
        const underperformingTable = $('adminReportUnderperformingTableBody')
        const agencyTable = $('adminReportAgencyTableBody')
        const punctualityTable = $('adminReportPunctualityTableBody')

        if (!report) {
            if (initial) initial.style.display = 'block'
            if (loading) loading.style.display = 'none'
            if (detailed) detailed.style.display = 'none'
            if (actions) actions.style.display = 'none'
            
            if (signature) {
                signature.innerHTML = '<div class="admin-loading-state"><i class="fas fa-spinner fa-spin"></i> Preparing report identity...</div>'
            }
            if (meta) {
                meta.innerHTML = '<span class="admin-loading-state"><i class="fas fa-spinner fa-spin"></i> Generating report...</span>'
            }
            return
        }

        if (initial) initial.style.display = 'none'
        if (loading) loading.style.display = 'none'
        if (detailed) detailed.style.display = 'block'
        if (actions) actions.style.display = 'flex'

        const summary = report.summary || {}
        const executive = report.executive_summary || {}
        const financials = report.financials || {}
        const routeInventory = report.route_inventory || {}
        const aiInsights = report.ai_insights || {}
        const operational = report.operational_metrics || {}
        const series = report.series || []
        const topRoutes = report.top_routes || []
        const routeDetails = report.route_details || topRoutes
        const topRoutesByVolume = routeInventory.top_routes_by_volume || []
        const underperformingRoutes = routeInventory.underperforming_routes || []
        const paymentBreakdown = financials.payment_breakdown || []
        const agencyEarnings = financials.agency_earnings || []
        const membershipDistribution = report.membership_distribution || {}
        const statusBreakdown = report.booking_status_breakdown || {}
        const fraudBreakdown = report.fraud_breakdown || {}
        const demandForecast = aiInsights.demand_forecast_accuracy || {}
        const pricingAdjustments = aiInsights.pricing_adjustments || {}
        const safetyMetrics = aiInsights.safety_metrics || {}
        const fraudLog = aiInsights.fraud_detection_log || {}
        const punctuality = operational.punctuality || {}
        const amenitiesPopularity = operational.amenities_popularity || {}
        const membershipGrowth = operational.membership_growth || {}

        if (signature) {
            signature.innerHTML = `
                <span class="admin-report-meta-chip"><i class="fas fa-calendar-check"></i> Generated ${escapeHtml(formatDateTime(report.generated_at))}</span>
                <span class="admin-report-meta-chip muted"><i class="fas fa-shield-check"></i> Digitally signed by SmartBus Admin Console</span>
                <span class="admin-report-meta-chip muted"><i class="fas fa-certificate"></i> Authenticity hash: ${escapeHtml(safeFileLabel(`${report.period}-${report.generated_at}`).slice(0, 18).toUpperCase())}</span>
            `
        }

        if (meta) {
            meta.innerHTML = `
                <span class="admin-report-meta-chip"><i class="fas fa-calendar-range"></i> ${escapeHtml(report.period_label || periodLabel(report.period))} report</span>
                <span class="admin-report-meta-chip muted"><i class="fas fa-clock"></i> ${escapeHtml(report.range?.label || '--')}</span>
                <span class="admin-report-meta-chip muted"><i class="fas fa-file-arrow-down"></i> CSV, JSON, and print-to-PDF exports available</span>
                <span class="admin-report-meta-chip muted"><i class="fas fa-wand-magic-sparkles"></i> Generated ${escapeHtml(formatDateTime(report.generated_at))}</span>
            `
        }

        if ($('adminReportUsers')) $('adminReportUsers').textContent = formatCompactNumber(summary.platform_users)
        if ($('adminReportOperators')) $('adminReportOperators').textContent = formatCompactNumber(summary.bus_operators)
        if ($('adminReportBuses')) $('adminReportBuses').textContent = formatCompactNumber(summary.active_buses)
        if ($('adminReportRoutes')) $('adminReportRoutes').textContent = formatCompactNumber(summary.active_routes)
        if ($('adminReportBookings')) $('adminReportBookings').textContent = formatCompactNumber(summary.confirmed_bookings)
        if ($('adminReportCancellations')) $('adminReportCancellations').textContent = formatCompactNumber(summary.cancelled_bookings)
        if ($('adminReportRevenue')) $('adminReportRevenue').textContent = formatCurrencyINR(summary.revenue_total)
        if ($('adminReportPricingDelta')) $('adminReportPricingDelta').textContent = `${formatCurrencyINR(summary.pricing_delta)} (${asNumber(summary.pricing_delta_pct).toFixed(1)}%)`
        if ($('adminReportBookedSeats')) $('adminReportBookedSeats').textContent = formatCompactNumber(summary.total_booked_seats)
        if ($('adminReportCompletedTrips')) $('adminReportCompletedTrips').textContent = formatCompactNumber(summary.completed_trips)
        if ($('adminReportNewPassengers')) $('adminReportNewPassengers').textContent = formatCompactNumber(executive.user_growth?.new_passengers)
        if ($('adminReportNewOperators')) $('adminReportNewOperators').textContent = formatCompactNumber(executive.user_growth?.new_operators)
        if ($('adminReportConversionRate')) $('adminReportConversionRate').textContent = formatPercent(summary.conversion_rate)
        if ($('adminReportRefunds')) $('adminReportRefunds').textContent = formatCurrencyINR(summary.refund_total)
        if ($('adminReportSurgeMix')) $('adminReportSurgeMix').textContent = `${asNumber(pricingAdjustments.surge_percentage).toFixed(1)}%`
        if ($('adminReportFraudTotal')) $('adminReportFraudTotal').textContent = formatCompactNumber(summary.fraud_alerts)

        if (highlights) {
            highlights.innerHTML = (report.highlights || []).length
                ? report.highlights.map((item) => `
                    <div class="admin-list-item">
                        <div>
                            <strong>${escapeHtml(item.title)}</strong>
                            <p>${escapeHtml(item.message)}</p>
                        </div>
                        <span class="admin-badge ${escapeHtml(item.badge_class || 'info')}">${escapeHtml(item.badge || 'Insight')}</span>
                    </div>
                `).join('')
                : '<div class="admin-empty-state">No report highlights are available for the selected period.</div>'
        }

        if (snapshot) {
            snapshot.innerHTML = `
                <article class="admin-report-snapshot-card">
                    <span>Payment volume</span>
                    <strong>${formatCurrencyINR(summary.payment_volume)}</strong>
                    <small>${escapeHtml(String(summary.successful_payments || 0))} successful payments and ${escapeHtml(String(summary.failed_payments || 0))} failed payments recorded.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Executive summary</span>
                    <strong>${formatCurrencyINR(executive.platform_health?.revenue_total)}</strong>
                    <small>${escapeHtml(String(executive.platform_health?.booked_seats || 0))} seats were booked and ${escapeHtml(String(executive.platform_health?.completed_trips || 0))} trips were completed.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Average occupancy</span>
                    <strong>${formatPercent(summary.avg_occupancy)}</strong>
                    <small>Occupancy is calculated from live schedule seat availability in the selected report window.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Conversion & cancellations</span>
                    <strong>${formatPercent(summary.conversion_rate)}</strong>
                    <small>${escapeHtml(String(executive.success_ratio?.successful_bookings || 0))} successful bookings versus ${escapeHtml(String(executive.success_ratio?.cancellations || 0))} cancellations.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Refund summary</span>
                    <strong>${formatCurrencyINR(summary.refund_total)}</strong>
                    <small>Total refunded amount from cancellations and policy-driven ticket reversals in this report.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>AI impact</span>
                    <strong>${formatCurrencyINR(executive.ai_impact?.uplift_value)}</strong>
                    <small>Dynamic pricing contributed ${escapeHtml(asNumber(executive.ai_impact?.uplift_percent).toFixed(1))}% uplift over stored base fares.</small>
                </article>
            `
        }

        if (routeTable) {
            routeTable.innerHTML = routeDetails.length
                ? routeDetails.map((route) => `
                    <tr data-search="${escapeHtml(String(route.route || '').toLowerCase())}">
                        <td><strong>${escapeHtml(route.route || '--')}</strong></td>
                        <td>${escapeHtml(String(route.bookings || 0))}</td>
                        <td>${escapeHtml(String(route.confirmed_bookings || 0))}</td>
                        <td>${escapeHtml(String(route.cancelled_bookings || 0))}</td>
                        <td>${formatCurrencyINR(route.revenue)}</td>
                        <td>${formatCurrencyINR(route.base_revenue)}</td>
                        <td>${formatCurrencyINR(route.ai_delta)}</td>
                        <td>${formatCurrencyINR(route.avg_fare)}</td>
                        <td>${formatPercent(route.occupancy_rate)}</td>
                    </tr>
                `).join('')
                : '<tr><td colspan="9" class="admin-empty-state">No route performance data is available for the selected report period.</td></tr>'
        }

        if (occupancyHeatmap) {
            const heatItems = routeInventory.occupancy_heatmap || []
            occupancyHeatmap.innerHTML = heatItems.length ? heatItems.map((item) => {
                const occupancy = asNumber(item.avg_occupancy)
                const intensity = Math.min(Math.max(occupancy / 100, 0), 1)
                const background = `linear-gradient(180deg, rgba(35, 100, 210, ${0.10 + intensity * 0.30}), rgba(216, 78, 85, ${0.06 + intensity * 0.18}))`
                return `
                    <article class="admin-report-heat-cell" style="background:${background}">
                        <strong>${formatPercent(occupancy)}</strong>
                        <span>${escapeHtml(item.label)}</span>
                        <small>${escapeHtml(String(item.schedule_count || 0))} schedules sampled</small>
                    </article>
                `
            }).join('') : '<div class="admin-empty-state">No occupancy heatmap data is available yet.</div>'
        }

        if (demandAccuracy) {
            const accuracyRows = demandForecast.rows || []
            demandAccuracy.innerHTML = `
                <div class="admin-list-item">
                    <div>
                        <strong>Average forecast accuracy</strong>
                        <p>Compared across ${escapeHtml(String(demandForecast.compared_schedules || 0))} schedules and ${escapeHtml(String(demandForecast.compared_routes || 0))} routes.</p>
                    </div>
                    <span class="admin-badge success">${escapeHtml(asNumber(demandForecast.average_accuracy).toFixed(1))}%</span>
                </div>
                ${accuracyRows.map((item) => `
                    <div class="admin-list-item">
                        <div>
                            <strong>${escapeHtml(item.route)}</strong>
                            <p>${escapeHtml(item.travel_date)} | Predicted occupancy ${escapeHtml(asNumber(item.predicted_occupancy).toFixed(1))}% vs actual ${escapeHtml(asNumber(item.actual_occupancy).toFixed(1))}%.</p>
                        </div>
                        <span class="admin-badge info">${escapeHtml(asNumber(item.accuracy).toFixed(1))}%</span>
                    </div>
                `).join('') || '<div class="admin-empty-state">No demand forecast accuracy samples are available for this period.</div>'}
            `
        }

        if (fraudSafety) {
            fraudSafety.innerHTML = `
                <article class="admin-report-snapshot-card">
                    <span>Fraud alerts</span>
                    <strong>${escapeHtml(String(fraudLog.total_alerts || 0))}</strong>
                    <small>${escapeHtml(String(fraudLog.critical_alerts || 0))} critical alerts and ${escapeHtml(String(fraudLog.high_alerts || 0))} high alerts were detected.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Bot-like attempts</span>
                    <strong>${escapeHtml(String(fraudLog.bot_like_attempts || 0))}</strong>
                    <small>Suspicious IP mismatch, repeated-account, and bot-like fraud patterns flagged by the system.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Women’s safety alerts</span>
                    <strong>${escapeHtml(String(safetyMetrics.total_alerts || 0))}</strong>
                    <small>${escapeHtml(String(safetyMetrics.resolved_alerts || 0))} alerts resolved during the selected report period.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Avg resolution time</span>
                    <strong>${escapeHtml(asNumber(safetyMetrics.avg_resolution_minutes).toFixed(1))} min</strong>
                    <small>Average response time for women’s safety alerts that reached a resolved state.</small>
                </article>
            `
        }

        if (operationalMetrics) {
            const topAmenity = (amenitiesPopularity.items || [])[0]
            operationalMetrics.innerHTML = `
                <article class="admin-report-snapshot-card">
                    <span>Punctuality</span>
                    <strong>${escapeHtml(asNumber(punctuality.average_delay_minutes).toFixed(1))} min</strong>
                    <small>Average delay from live stop updates across all agencies that reported actual reaching times.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Top amenity</span>
                    <strong>${escapeHtml(topAmenity?.amenity || 'No data')}</strong>
                    <small>Based on amenities present on buses that received confirmed bookings in the selected period.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Membership growth</span>
                    <strong>${escapeHtml(String(membershipGrowth.upgrades || 0))}</strong>
                    <small>Successful premium membership upgrades captured through paid plan activations.</small>
                </article>
                <article class="admin-report-snapshot-card">
                    <span>Membership revenue</span>
                    <strong>${formatCurrencyINR(membershipGrowth.revenue)}</strong>
                    <small>Premium plan activation revenue recorded through membership payments.</small>
                </article>
            `
        }

        if (topVolumeTable) {
            topVolumeTable.innerHTML = topRoutesByVolume.length ? topRoutesByVolume.map((route) => `
                <tr data-search="${escapeHtml(String(route.route || '').toLowerCase())}">
                    <td><strong>${escapeHtml(route.route || '--')}</strong></td>
                    <td>${escapeHtml(String(route.confirmed_bookings || 0))}</td>
                    <td>${escapeHtml(String(route.bookings || 0))}</td>
                    <td>${formatCurrencyINR(route.revenue)}</td>
                </tr>
            `).join('') : '<tr><td colspan="4" class="admin-empty-state">No top route volume data is available.</td></tr>'
        }

        if (underperformingTable) {
            underperformingTable.innerHTML = underperformingRoutes.length ? underperformingRoutes.map((route) => `
                <tr data-search="${escapeHtml(String(route.route || '').toLowerCase())}">
                    <td><strong>${escapeHtml(route.route || '--')}</strong></td>
                    <td>${formatPercent(route.occupancy_rate)}</td>
                    <td>${escapeHtml(String(route.confirmed_bookings || 0))}</td>
                    <td>${formatCurrencyINR(route.revenue)}</td>
                </tr>
            `).join('') : '<tr><td colspan="4" class="admin-empty-state">No underperforming route data is available.</td></tr>'
        }

        if (agencyTable) {
            agencyTable.innerHTML = agencyEarnings.length ? agencyEarnings.map((agency) => `
                <tr data-search="${escapeHtml(String(agency.name || '').toLowerCase())}">
                    <td><strong>${escapeHtml(agency.name || '--')}</strong></td>
                    <td>${escapeHtml(String(agency.bookings || 0))}</td>
                    <td>${formatCurrencyINR(agency.revenue)}</td>
                    <td>${formatCurrencyINR(agency.avg_booking_value)}</td>
                </tr>
            `).join('') : '<tr><td colspan="4" class="admin-empty-state">No agency earnings data is available.</td></tr>'
        }

        if (punctualityTable) {
            const punctualityRows = punctuality.agency_breakdown || []
            punctualityTable.innerHTML = punctualityRows.length ? punctualityRows.map((agency) => `
                <tr data-search="${escapeHtml(String(agency.agency || '').toLowerCase())}">
                    <td><strong>${escapeHtml(agency.agency || '--')}</strong></td>
                    <td>${escapeHtml(asNumber(agency.avg_delay_minutes).toFixed(1))} min</td>
                    <td>${escapeHtml(String(agency.stop_updates || 0))}</td>
                </tr>
            `).join('') : '<tr><td colspan="3" class="admin-empty-state">No punctuality data is available yet.</td></tr>'
        }

        upsertChart('adminReportRevenueChart', 'adminReportRevenueChart', {
            type: 'bar',
            data: {
                labels: series.map((item) => item.label),
                datasets: [
                    {
                        label: 'Optimized revenue',
                        data: series.map((item) => asNumber(item.revenue)),
                        backgroundColor: 'rgba(35, 100, 210, 0.76)',
                        borderRadius: 14,
                        borderSkipped: false,
                        order: 2,
                    },
                    {
                        label: 'Base revenue',
                        type: 'line',
                        data: series.map((item) => asNumber(item.base_revenue)),
                        borderColor: '#d84e55',
                        backgroundColor: 'rgba(216, 78, 85, 0.12)',
                        borderWidth: 3,
                        pointRadius: 3,
                        tension: 0.32,
                        fill: false,
                        order: 1,
                    },
                ],
            },
            options: buildCartesianChartOptions({
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.dataset.label}: ${formatCurrencyINR(context.parsed.y ?? context.parsed)}`),
                },
            }, {
                x: {
                    grid: {
                        display: false,
                    },
                    ticks: {
                        maxRotation: 0,
                        minRotation: 0,
                    },
                },
                y: {
                    ticks: {
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
            }),
        })

        upsertChart('adminReportStatusChart', 'adminReportStatusChart', {
            type: 'doughnut',
            data: {
                labels: ['Confirmed', 'Pending', 'Completed', 'Cancelled'],
                datasets: [{
                    data: [
                        asNumber(statusBreakdown.confirmed),
                        asNumber(statusBreakdown.pending),
                        asNumber(statusBreakdown.completed),
                        asNumber(statusBreakdown.cancelled),
                    ],
                    backgroundColor: ['#18805e', '#f8b84e', '#2364d2', '#d84e55'],
                    borderColor: '#ffffff',
                    borderWidth: 4,
                    hoverOffset: 8,
                }],
            },
            options: buildChartOptions({
                cutout: '60%',
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.raw))} bookings`),
                },
            }),
        })

        upsertChart('adminReportPaymentChart', 'adminReportPaymentChart', {
            type: 'doughnut',
            data: {
                labels: paymentBreakdown.map((item) => item.label),
                datasets: [{
                    data: paymentBreakdown.map((item) => asNumber(item.count)),
                    backgroundColor: ['#2364d2', '#18805e', '#f8b84e', '#d84e55', '#10233f', '#7c3aed'],
                    borderColor: '#ffffff',
                    borderWidth: 4,
                    hoverOffset: 8,
                }],
            },
            options: buildChartOptions({
                cutout: '60%',
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => {
                        const item = paymentBreakdown[context.dataIndex] || {}
                        const volumeText = item.method === 'loyalty_points'
                            ? `${new Intl.NumberFormat('en-IN').format(asNumber(item.amount))} points`
                            : formatCurrencyINR(item.amount)
                        return `${context.label}: ${item.count || 0} transactions | ${volumeText}`
                    }),
                },
            }),
        })

        upsertChart('adminReportAgencyChart', 'adminReportAgencyChart', {
            type: 'bar',
            data: {
                labels: agencyEarnings.slice(0, 6).map((item) => item.name),
                datasets: [{
                    label: 'Revenue',
                    data: agencyEarnings.slice(0, 6).map((item) => asNumber(item.revenue)),
                    backgroundColor: '#10233f',
                    borderRadius: 12,
                    borderSkipped: false,
                }],
            },
            options: buildCartesianChartOptions({
                indexAxis: 'y',
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Revenue: ${formatCurrencyINR(context.parsed.x)}`),
                },
            }, {
                x: {
                    ticks: {
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
                y: {
                    grid: {
                        display: false,
                    },
                },
            }),
        })

        upsertChart('adminReportPeakDaysChart', 'adminReportPeakDaysChart', {
            type: 'line',
            data: {
                labels: (routeInventory.peak_travel_days || []).map((item) => item.day),
                datasets: [{
                    label: 'Bookings',
                    data: (routeInventory.peak_travel_days || []).map((item) => asNumber(item.bookings)),
                    borderColor: '#d84e55',
                    backgroundColor: 'rgba(216, 78, 85, 0.15)',
                    tension: 0.32,
                    fill: true,
                    pointRadius: 4,
                }],
            },
            options: buildCartesianChartOptions({
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.parsed.y))} bookings`),
                },
            }, {
                x: {
                    grid: {
                        display: false,
                    },
                },
                y: {
                    ticks: {
                        precision: 0,
                    },
                },
            }),
        })

        upsertChart('adminReportPricingMixChart', 'adminReportPricingMixChart', {
            type: 'doughnut',
            data: {
                labels: ['Surge Price', 'Base Price'],
                datasets: [{
                    data: [asNumber(pricingAdjustments.surge_tickets), asNumber(pricingAdjustments.base_tickets)],
                    backgroundColor: ['#d84e55', '#18805e'],
                    borderColor: '#ffffff',
                    borderWidth: 4,
                    hoverOffset: 8,
                }],
            },
            options: buildChartOptions({
                cutout: '60%',
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.raw))} tickets`),
                },
            }),
        })

        upsertChart('adminReportRouteChart', 'adminReportRouteChart', {
            type: 'bar',
            data: {
                labels: topRoutes.slice(0, 6).map((route) => formatRouteChartLabel(route.route)),
                datasets: [{
                    label: 'Revenue',
                    data: topRoutes.slice(0, 6).map((route) => asNumber(route.revenue)),
                    backgroundColor: '#18805e',
                    borderRadius: 12,
                    borderSkipped: false,
                }],
            },
            options: buildCartesianChartOptions({
                indexAxis: 'y',
                plugins: {
                    legend: createLegendOptions(false),
                    tooltip: createTooltipOptions((context) => `Revenue: ${formatCurrencyINR(context.parsed.x)}`),
                },
            }, {
                x: {
                    ticks: {
                        callback(value) {
                            return formatCompactCurrencyINR(value)
                        },
                    },
                },
                y: {
                    grid: {
                        display: false,
                    },
                },
            }),
        })

        upsertChart('adminReportMembershipChart', 'adminReportMembershipChart', {
            type: 'doughnut',
            data: {
                labels: ['Regular', 'Silver', 'Gold', 'Platinum'],
                datasets: [{
                    data: [
                        asNumber(membershipDistribution.regular),
                        asNumber(membershipDistribution.silver),
                        asNumber(membershipDistribution.gold),
                        asNumber(membershipDistribution.platinum),
                    ],
                    backgroundColor: ['#10233f', '#f8b84e', '#d84e55', '#18805e'],
                    borderColor: '#ffffff',
                    borderWidth: 4,
                    hoverOffset: 8,
                }],
            },
            options: buildChartOptions({
                cutout: '60%',
                plugins: {
                    legend: createLegendOptions(true),
                    tooltip: createTooltipOptions((context) => `${context.label}: ${new Intl.NumberFormat('en-IN').format(asNumber(context.raw))} users`),
                },
            }),
        })
    }

    function renderPeakDays() {
        const tableBody = $('adminPeakDaysTableBody')
        if (!tableBody) return
        tableBody.innerHTML = state.peakDays.length ? state.peakDays.map((event) => {
            const searchText = [event.event_name, event.type].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${formatDateOnly(event.date)}</strong></td>
                    <td>${escapeHtml(event.event_name)}</td>
                    <td><span class="admin-badge info">${escapeHtml(event.type.toUpperCase())}</span></td>
                    <td>${event.multiplier_override ? `<strong>${event.multiplier_override}x</strong>` : '<span class="admin-badge ghost">Rule-based</span>'}</td>
                    <td><span class="admin-badge ${event.is_active ? 'success' : 'danger'}">${event.is_active ? 'Active' : 'Inactive'}</span></td>
                    <td>
                        <div class="admin-inline-actions">
                            <button class="admin-btn small secondary" data-action="toggle-peak-day" data-id="${escapeHtml(event.id)}" data-next-active="${!event.is_active}">${event.is_active ? 'Disable' : 'Enable'}</button>
                            <button class="admin-btn small danger" data-action="delete-peak-day" data-id="${escapeHtml(event.id)}">Delete</button>
                        </div>
                    </td>
                </tr>
            `
        }).join('') : '<tr><td colspan="6" class="admin-empty-state">No peak days configured yet.</td></tr>'
    }

    function renderPricingRules() {
        const tableBody = $('adminPricingRulesTableBody')
        if (!tableBody) return
        tableBody.innerHTML = state.pricingRules.length ? state.pricingRules.map((rule) => {
            const searchText = [rule.rule_name].join(' ').toLowerCase()
            return `
                <tr data-search="${escapeHtml(searchText)}">
                    <td><strong>${escapeHtml(rule.rule_name)}</strong></td>
                    <td>${asNumber(rule.min_days)} days</td>
                    <td>${asNumber(rule.max_days)} days</td>
                    <td><strong class="success">${asNumber(rule.multiplier).toFixed(2)}x</strong></td>
                    <td>${asNumber(rule.priority)}</td>
                    <td><span class="admin-badge ${rule.is_active ? 'success' : 'danger'}">${rule.is_active ? 'Active' : 'Inactive'}</span></td>
                    <td>
                        <div class="admin-inline-actions">
                            <button class="admin-btn small secondary" data-action="toggle-pricing-rule" data-id="${escapeHtml(rule.id)}" data-next-active="${!rule.is_active}">${rule.is_active ? 'Disable' : 'Enable'}</button>
                            <button class="admin-btn small danger" data-action="delete-pricing-rule" data-id="${escapeHtml(rule.id)}">Delete</button>
                        </div>
                    </td>
                </tr>
            `
        }).join('') : '<tr><td colspan="7" class="admin-empty-state">No pricing rules defined.</td></tr>'
    }

    function renderInspectedBus() {
        const panel = $('adminBusInspectPanel')
        if (!panel || !state.inspectedBusSeats) return
        const inspected = state.inspectedBusSeats
        const pinkSeats = normalizeList(inspected, ['seats']).filter((seat) => seat.is_pink_seat).length
        panel.innerHTML = `
            <strong>${escapeHtml(inspected.bus?.bus_number || 'Bus inspection')}</strong>
            <p class="admin-card-subtitle">${escapeHtml(routeLabel(inspected.bus?.route?.source, inspected.bus?.route?.destination))}</p>
            <div class="admin-metric-list">
                <article><strong>${escapeHtml(String(inspected.total_seats || 0))}</strong><span>Total seats</span></article>
                <article><strong>${escapeHtml(String(inspected.configured_seats || 0))}</strong><span>Configured seats</span></article>
                <article><strong>${escapeHtml(String(inspected.available_seats || 0))}</strong><span>Available seats</span></article>
                <article><strong>${formatPercent(inspected.occupancy)}</strong><span>Occupancy</span></article>
                <article><strong>${escapeHtml(String(pinkSeats))}</strong><span>Pink seats</span></article>
            </div>
            ${inspected.capacity_warning ? `<p class="admin-card-subtitle" style="margin-top:12px;">${escapeHtml(inspected.capacity_warning)}</p>` : ''}
        `
    }

    function renderCurrentPage() {
        setSidebarBadges()
        switch (currentTab()) {
            case 'dashboard':
                renderDashboard()
                break
            case 'users':
                renderUsers()
                break
            case 'operators':
                renderOperators()
                break
            case 'buses':
                renderBuses()
                renderInspectedBus()
                break
            case 'routes':
                renderRoutes()
                break
            case 'bookings':
                renderBookings()
                break
            case 'revenue':
                renderRevenue()
                break
            case 'demand-forecast':
                renderDemandForecast()
                break
            case 'pricing':
                renderPricing()
                break
            case 'fraud-detection':
                renderFraud()
                break
            case 'notifications':
                renderNotifications()
                break
            case 'peak-days':
                renderPeakDays()
                break
            case 'pricing-rules':
                renderPricingRules()
                break
            case 'membership':
                renderMembership()
                break
            case 'reports':
                renderReports()
                break
            default:
                renderDashboard()
                break
        }
        applySearchFilter()
    }

    async function toggleUserState(userId, nextActive) {
        await api.updateAdminUser(userId, { is_active: nextActive })
        addAlert(`User ${nextActive ? 'activated' : 'suspended'} successfully.`, 'success')
        await loadData()
    }

    async function verifyOperator(userId, nextVerified) {
        await api.updateAdminUser(userId, { is_verified: nextVerified })
        addAlert(`Operator ${nextVerified ? 'approved' : 'set back to pending'} successfully.`, 'success')
        await loadData()
    }

    async function saveMembership(userId) {
        const select = $(`membership-select-${userId}`)
        const membershipType = select?.value
        if (!membershipType) return
        await api.updateAdminUser(userId, { membership_type: membershipType })
        addAlert('Membership updated successfully.', 'success')
        await loadData()
    }

    async function inspectBus(busId) {
        state.inspectedBusSeats = await api.getSeatAvailability(busId)
        renderInspectedBus()
        addAlert('Seat inventory loaded for the selected bus.', 'info')
    }

    async function resolveFraud(alertId) {
        await api.resolveFraudAlert(alertId, 'Resolved from admin control panel')
        addAlert('Fraud alert resolved.', 'success')
        await loadData()
    }

    async function submitNotificationForm(event) {
        event.preventDefault()
        const payload = {
            audience: $('adminNotificationAudience')?.value || 'all',
            notification_type: $('adminNotificationType')?.value || 'system_update',
            title: $('adminNotificationTitle')?.value || '',
            message: $('adminNotificationMessage')?.value || '',
        }
        await api.broadcastAdminNotification(payload)
        event.target.reset()
        addAlert('Notification broadcast queued successfully.', 'success')
        await loadData()
    }

    async function runMlTest() {
        const result = await api.testMLModels()
        addAlert(result.message || 'Model test completed successfully.', 'success')
        await loadData()
    }

    async function loadData() {
        const results = await Promise.allSettled([
            api.getAdminStats(),
            api.getDemandAnalytics(),
            api.getAdminUsers(),
            api.getAdminBuses(),
            api.getAdminRoutes(),
            api.getAdminBookings(),
            api.getAdminPayments(),
            api.getFraudAlerts({ days: 60 }),
            api.getAdminNotifications(),
            api.getPeakDays(),
            api.getPricingRules(),
            api.getMLDashboard(),
            api.getMLInsights(),
        ])

        state.stats = settleValue(results[0], {})
        state.analytics = settleValue(results[1], {})
        state.users = normalizeList(settleValue(results[2], {}), ['users'])
        state.buses = normalizeList(settleValue(results[3], []))
        state.routes = normalizeList(settleValue(results[4], []))
        state.bookings = normalizeList(settleValue(results[5], {}), ['bookings'])
        state.payments = normalizeList(settleValue(results[6], []))
        state.fraud = settleValue(results[7], { alerts: [], summary: {} })
        state.fraud.alerts = normalizeList(state.fraud, ['alerts'])
        state.notifications = normalizeList(settleValue(results[8], {}), ['notifications'])
        state.peakDays = normalizeList(settleValue(results[9], {}), ['results'])
        state.pricingRules = normalizeList(settleValue(results[10], {}), ['results'])
        state.mlDashboard = settleValue(results[11], {})
        state.mlInsights = settleValue(results[12], {})

        // Report loading is now explicitly triggered by the 'Generate' button

        renderCurrentPage()
    }

    function attachEventHandlers() {
        $('adminSearchInput')?.addEventListener('input', applySearchFilter)
        $('adminLogoutLink')?.addEventListener('click', async (event) => {
            event.preventDefault()
            try {
                await api.logout()
            } catch (error) {
                console.warn('Admin logout failed:', error)
            }
            window.location.href = '/login.html'
        })
        $('adminNotificationForm')?.addEventListener('submit', (event) => {
            submitNotificationForm(event).catch((error) => addAlert(error.message || 'Failed to send notification.', 'error'))
        })
        $('adminRefreshMlButton')?.addEventListener('click', () => {
            loadData().then(() => addAlert('AI monitoring data refreshed.', 'success')).catch((error) => addAlert(error.message || 'Failed to refresh AI data.', 'error'))
        })
        $('adminTestMlButton')?.addEventListener('click', () => {
            runMlTest().catch((error) => addAlert(error.message || 'ML test failed.', 'error'))
        })
        $('adminReportGenerateBtn')?.addEventListener('click', () => {
            const period = $('adminReportPeriod')?.value
            loadReportData(period)
        })

        $('adminDownloadReportPdf')?.addEventListener('click', () => triggerServerDownload('pdf'))
        $('adminDownloadReportCsv')?.addEventListener('click', () => triggerServerDownload('csv'))
        $('adminDownloadReportJson')?.addEventListener('click', () => triggerServerDownload('json'))
        document.addEventListener('click', (event) => {
            const action = event.target.closest('[data-action]')
            if (!action) return
            if (action.dataset.action === 'toggle-user') {
                toggleUserState(action.dataset.userId, action.dataset.nextActive === 'true').catch((error) => addAlert(error.message || 'Unable to update user status.', 'error'))
            } else if (action.dataset.action === 'verify-operator') {
                verifyOperator(action.dataset.userId, action.dataset.nextVerified === 'true').catch((error) => addAlert(error.message || 'Unable to update operator verification.', 'error'))
            } else if (action.dataset.action === 'inspect-bus') {
                inspectBus(action.dataset.busId).catch((error) => addAlert(error.message || 'Unable to inspect bus seats.', 'error'))
            } else if (action.dataset.action === 'resolve-fraud') {
                resolveFraud(action.dataset.alertId).catch((error) => addAlert(error.message || 'Unable to resolve fraud alert.', 'error'))
            } else if (action.dataset.action === 'save-membership') {
                saveMembership(action.dataset.userId).catch((error) => addAlert(error.message || 'Unable to update membership.', 'error'))
            } else if (action.dataset.action === 'toggle-peak-day') {
                api.updatePeakDay(action.dataset.id, { is_active: action.dataset.nextActive === 'true' })
                    .then(() => loadData())
                    .catch((error) => addAlert(error.message || 'Failed to update peak day.', 'error'))
            } else if (action.dataset.action === 'delete-peak-day') {
                if (confirm('Delete this peak day?')) {
                    api.deletePeakDay(action.dataset.id).then(() => loadData())
                }
            } else if (action.dataset.action === 'toggle-pricing-rule') {
                api.updatePricingRule(action.dataset.id, { is_active: action.dataset.nextActive === 'true' })
                    .then(() => loadData())
                    .catch((error) => addAlert(error.message || 'Failed to update pricing rule.', 'error'))
            } else if (action.dataset.action === 'delete-pricing-rule') {
                if (confirm('Delete this pricing rule?')) {
                    api.deletePricingRule(action.dataset.id).then(() => loadData())
                }
            }
        })
    }

    document.addEventListener('DOMContentLoaded', () => {
        setAdminProfile()
        attachEventHandlers()
        loadData().catch((error) => {
            console.error('Failed to initialize admin portal:', error)
            addAlert(error.message || 'Failed to load admin control panel data.', 'error')
        })
    })
})()
