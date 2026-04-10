;(function () {
    const api = window.api

    const state = {
        user: null,
        membership: null,
        loyalty: null,
        notifications: [],
        bookings: [],
        savedRoutes: [],
        searchResults: [],
        searchCriteria: null,
        schedule: null,
        selectedSeats: new Set(),
        passengerDetailsVisible: false,
        latestPriceInfo: null,
        activeBooking: null,
    }

    function getKnownProfileGender() {
        const gender = String(state.user?.gender || '').trim().toLowerCase()
        return ['male', 'female', 'other'].includes(gender) ? gender : ''
    }

    let seatToastTimer = null
    function showSeatToast(message, icon = '🚫') {
        let toast = document.getElementById('seat-toast')
        if (!toast) {
            toast = document.createElement('div')
            toast.id = 'seat-toast'
            toast.innerHTML = '<span id="seat-toast-icon" style="font-size:18px;flex-shrink:0"></span><span id="seat-toast-text"></span>'
            document.body.appendChild(toast)
        }
        const textEl = document.getElementById('seat-toast-text')
        const iconEl = document.getElementById('seat-toast-icon')
        if (textEl) textEl.textContent = message
        if (iconEl) iconEl.textContent = icon
        toast.classList.add('show')
        if (seatToastTimer) clearTimeout(seatToastTimer)
        seatToastTimer = setTimeout(() => toast.classList.remove('show'), 4000)
    }

    function getFavoriteBusMeta(item) {
        return item?.favorite_bus || {}
    }


    const passengerRouteMap = {
        'dashboard.html': '/dashboard/',
        'search.html': '/search-buses/',
        'payment.html': '/payment.html',
        'upcoming-trips.html': '/upcoming-trips/',
        'booking-history.html': '/booking-history/',
        'cancellation.html': '/cancel-booking/',
        'saved-routes.html': '/saved-routes/',
        'favorite-buses.html': '/favorite-buses/',
        'loyalty.html': '/loyalty/',
        'membership.html': '/membership/',
        'notifications.html': '/notifications/',
        'location-reminder.html': '/location-reminder/',
        'profile.html': '/profile/',
        'booking-success.html': '/booking-confirmation/',
        'seat-selection.html': '/seat-selection/',
    }

    const passengerNavItems = [
        { page: 'dashboard.html', label: 'Dashboard', icon: 'fa-th-large' },
        { page: 'search.html', label: 'Search Buses', icon: 'fa-search' },
        { page: 'upcoming-trips.html', label: 'My Trips', icon: 'fa-route' },
        { page: 'booking-history.html', label: 'Booking History', icon: 'fa-clock-rotate-left' },
        { page: 'favorite-buses.html', label: 'Favorite Buses', icon: 'fa-star' },
        { page: 'saved-routes.html', label: 'Saved Routes', icon: 'fa-bookmark' },
        { page: 'loyalty.html', label: 'Loyalty Points', icon: 'fa-coins' },
        { page: 'membership.html', label: 'Premium Membership', icon: 'fa-crown' },
        { page: 'notifications.html', label: 'Notifications', icon: 'fa-bell' },
        { page: 'profile.html', label: 'Profile', icon: 'fa-user-circle' },
    ]

    const protectedPages = new Set([
        'dashboard.html',
        'payment.html',
        'my-bookings.html',
        'loyalty.html',
        'membership.html',
        'notifications.html',
        'profile.html',
        'booking-success.html',
        'favorite-buses.html',
        'saved-routes.html',
        'upcoming-trips.html',
        'cancellation.html',
        'booking-history.html',
        'location-reminder.html',
    ])

    function getPageName() {
        const pathname = window.location.pathname.replace(/\/+$/, '') || '/'
        if (pathname === '/dashboard') return 'dashboard.html'
        if (pathname === '/search-buses' || pathname === '/buses') return 'search.html'
        if (pathname === '/payment') return 'payment.html'
        if (pathname === '/upcoming-trips') return 'upcoming-trips.html'
        if (pathname === '/booking-history') return 'booking-history.html'
        if (pathname === '/cancel-booking') return 'cancellation.html'
        if (pathname === '/saved-routes') return 'saved-routes.html'
        if (pathname === '/favorite-buses') return 'favorite-buses.html'
        if (pathname === '/loyalty') return 'loyalty.html'
        if (pathname === '/membership') return 'membership.html'
        if (pathname === '/notifications') return 'notifications.html'
        if (pathname === '/location-reminder') return 'location-reminder.html'
        if (pathname === '/profile') return 'profile.html'
        if (pathname === '/booking-confirmation') return 'booking-success.html'
        if (pathname === '/seat-selection') return 'seat-selection.html'
        if (/^\/bus\/[^/]+$/.test(pathname)) return 'seat-selection.html'
        const path = pathname.split('/').pop()
        return path || 'index.html'
    }

    function getPassengerRoute(pageName) {
        return passengerRouteMap[pageName] || `/${pageName}`
    }

    function getBusDetailPath(scheduleId) {
        return scheduleId ? `/bus/${encodeURIComponent(scheduleId)}/` : getPassengerRoute('seat-selection.html')
    }

    function getRouteScheduleId() {
        const match = window.location.pathname.match(/^\/bus\/([^/]+)\/?$/)
        return match ? decodeURIComponent(match[1]) : ''
    }

    function $(id) {
        return document.getElementById(id)
    }

    function qs(selector, root = document) {
        return root.querySelector(selector)
    }

    function qsa(selector, root = document) {
        return Array.from(root.querySelectorAll(selector))
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;')
    }

    function initialsFromName(name) {
        return String(name || 'Passenger')
            .split(/\s+/)
            .filter(Boolean)
            .slice(0, 2)
            .map((part) => part[0].toUpperCase())
            .join('')
    }

    function buildAvatarDataUri(name) {
        const initials = initialsFromName(name)
        const svg = `
            <svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
                <rect width="128" height="128" rx="64" fill="#1A3E7A"/>
                <text x="50%" y="50%" text-anchor="middle" dominant-baseline="central"
                    font-family="Arial, sans-serif" font-size="42" font-weight="700" fill="#ffffff">${initials}</text>
            </svg>
        `
        return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`
    }

    function getFullName(user = state.user) {
        if (!user) return 'Passenger'
        const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ').trim()
        return fullName || user.username || user.email || 'Passenger'
    }

    function getMembershipLabel() {
        const membershipType =
            state.membership?.membership_label ||
            state.membership?.current_plan?.title ||
            state.user?.membership_type

        if (!membershipType) {
            return 'Regular Member'
        }

        return String(membershipType).replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase())
    }

    function getNotificationPayload(payload) {
        if (Array.isArray(payload)) return payload
        if (Array.isArray(payload?.notifications)) return payload.notifications
        return []
    }

    function getDemandCss(level) {
        const normalized = String(level || '').toLowerCase()
        if (normalized.includes('high')) return 'high'
        if (normalized.includes('medium')) return 'med'
        return 'low'
    }

    function getStatusBadgeClass(status) {
        const normalized = String(status || '').toLowerCase()
        if (normalized === 'cancelled') return 'badge-red'
        if (normalized === 'completed') return 'badge-green'
        return 'badge-blue'
    }

    function getNotificationIconClass(type) {
        const normalized = String(type || '').toLowerCase()
        if (normalized.includes('price') || normalized.includes('demand')) return 'icon-price'
        if (normalized.includes('booking')) return 'icon-booking'
        return 'icon-system'
    }

    function getNotificationIcon(type) {
        const normalized = String(type || '').toLowerCase()
        if (normalized.includes('price')) return 'fa-chart-line'
        if (normalized.includes('demand')) return 'fa-fire'
        if (normalized.includes('booking')) return 'fa-check-circle'
        return 'fa-bell'
    }

    function buildPricingReasonMeta(label, tone = 'special', icon = 'fa-bolt') {
        return { label, tone, icon }
    }

    function getPricingReasonBadges(priceInfo = {}, options = {}) {
        const adjustments = Array.isArray(priceInfo?.price_breakdown?.adjustments)
            ? priceInfo.price_breakdown.adjustments
            : []
        const surgeReasons = Array.isArray(priceInfo?.surge_info?.surge_reasons)
            ? priceInfo.surge_info.surge_reasons
            : []
        const requestedSeats = Number(options.requestedSeats || 0)
        const badgeMap = new Map()

        adjustments.forEach((adjustment) => {
            const typeText = String(adjustment?.type || '').toLowerCase()
            if (typeText.includes('festival') || typeText.includes('holiday pricing')) {
                badgeMap.set('festival', buildPricingReasonMeta('Festival Pricing', 'festival', 'fa-star'))
            } else if (typeText.includes('special day') || typeText.includes('holiday') || typeText.includes('new year') || typeText.includes('weekend')) {
                badgeMap.set('special', buildPricingReasonMeta('Special Day', 'special', 'fa-calendar-day'))
            } else if (typeText.includes('group booking')) {
                badgeMap.set('group', buildPricingReasonMeta('Group Booking Premium', 'group', 'fa-users'))
            } else if (typeText.includes('high demand') || typeText.includes('route demand')) {
                badgeMap.set('demand', buildPricingReasonMeta('High Demand', 'demand', 'fa-fire'))
            } else if (typeText.includes('peak season')) {
                badgeMap.set('peak', buildPricingReasonMeta('Peak Season', 'festival', 'fa-sun'))
            }
        })

        surgeReasons.forEach((reason) => {
            const reasonText = String(reason || '').toLowerCase()
            if (reasonText.includes('festival') || reasonText.includes('holiday pricing')) {
                badgeMap.set('festival', buildPricingReasonMeta('Festival Pricing', 'festival', 'fa-star'))
            } else if (reasonText.includes('group booking')) {
                badgeMap.set('group', buildPricingReasonMeta('Group Booking Premium', 'group', 'fa-users'))
            } else if (reasonText.includes('demand') || reasonText.includes('occupancy')) {
                badgeMap.set('demand', buildPricingReasonMeta('High Demand', 'demand', 'fa-fire'))
            } else if (reasonText.includes('special') || reasonText.includes('holiday') || reasonText.includes('new year') || reasonText.includes('weekend')) {
                badgeMap.set('special', buildPricingReasonMeta('Special Day', 'special', 'fa-calendar-day'))
            }
        })

        if (!badgeMap.has('group') && requestedSeats >= 3) {
            badgeMap.set('group', buildPricingReasonMeta('Group Booking Premium', 'group', 'fa-users'))
        }

        const demandLevel = String(priceInfo?.demand_level || '').toLowerCase()
        if (!badgeMap.has('demand') && (demandLevel.includes('high') || demandLevel.includes('very_high'))) {
            badgeMap.set('demand', buildPricingReasonMeta('High Demand', 'demand', 'fa-fire'))
        }

        return Array.from(badgeMap.values()).slice(0, 4)
    }

    function renderPricingReasonBadges(priceInfo = {}, options = {}) {
        const badges = getPricingReasonBadges(priceInfo, options)
        if (!badges.length) return ''
        return badges
            .map((badge) => `
                <span class="pricing-label ${escapeHtml(badge.tone)}">
                    <i class="fas ${escapeHtml(badge.icon)}"></i>
                    ${escapeHtml(badge.label)}
                </span>
            `)
            .join('')
    }

    function getStoredBookingDraft() {
        try {
            return JSON.parse(sessionStorage.getItem('busBookingDraft') || '{}')
        } catch (error) {
            console.warn('Unable to parse stored booking draft:', error)
            return {}
        }
    }

    function setStoredBookingDraft(draft) {
        sessionStorage.setItem('busBookingDraft', JSON.stringify(draft))
    }

    function getStoredMembershipDraft() {
        try {
            return JSON.parse(sessionStorage.getItem('membershipPurchaseDraft') || '{}')
        } catch (error) {
            console.warn('Unable to parse stored membership draft:', error)
            return {}
        }
    }

    function setStoredMembershipDraft(draft) {
        sessionStorage.setItem('membershipPurchaseDraft', JSON.stringify(draft))
    }

    function clearStoredMembershipDraft() {
        sessionStorage.removeItem('membershipPurchaseDraft')
    }

    function getStoredBookingResult() {
        try {
            return JSON.parse(sessionStorage.getItem('latestBookingResult') || '{}')
        } catch (error) {
            console.warn('Unable to parse latest booking result:', error)
            return {}
        }
    }

    function setStoredBookingResult(result) {
        sessionStorage.setItem('latestBookingResult', JSON.stringify(result))
    }

    function updateNotificationBadges(unreadCount) {
        qsa('.unread-badge').forEach((badge) => {
            badge.textContent = String(unreadCount || 0)
        })
    }

    function updateUserShell() {
        const name = getFullName()
        const avatar = buildAvatarDataUri(name)

        qsa('.profile-img').forEach((img) => {
            img.src = avatar
            img.alt = `${name} avatar`
        })

        const largeAvatar = $('profile-avatar')
        if (largeAvatar) {
            largeAvatar.src = avatar
            largeAvatar.style.display = 'block'
        }

        const fallbackAvatar = $('profile-avatar-fallback')
        if (fallbackAvatar) {
            fallbackAvatar.textContent = initialsFromName(name)
            fallbackAvatar.style.display = largeAvatar ? 'none' : 'flex'
        }

        const hour = new Date().getHours()
        let greeting = 'Welcome back'
        if (hour < 12) greeting = 'Good Morning'
        else if (hour < 17) greeting = 'Good Afternoon'
        else greeting = 'Good Evening'

        if ($('dashboard-welcome-title')) $('dashboard-welcome-title').textContent = `${greeting}, ${name.split(' ')[0]}`
        if ($('dashboard-user-name')) $('dashboard-user-name').textContent = name
        if ($('dashboard-user-membership')) $('dashboard-user-membership').textContent = getMembershipLabel()
        if ($('bo_profile_name')) $('bo_profile_name').textContent = name
        if ($('bo_profile_role')) $('bo_profile_role').textContent = getMembershipLabel()
        if ($('adminName')) $('adminName').textContent = name
        if ($('adminAvatar')) $('adminAvatar').src = avatar
    }

    function renderPassengerSidebar(pageName = getPageName()) {
        const sidebar = qs('.dashboard-container .sidebar')
        const nav = sidebar?.querySelector('.sidebar-nav')
        const footer = sidebar?.querySelector('.sidebar-footer')
        const logoLink = sidebar?.querySelector('.sidebar-logo')

        if (!nav || sidebar.classList.contains('search-filter-sidebar')) {
            return
        }

        nav.innerHTML = passengerNavItems
            .map((item) => `
                <a href="${getPassengerRoute(item.page)}" class="nav-item ${pageName === item.page ? 'active' : ''}">
                    <i class="fas ${item.icon}"></i>
                    <span>${item.label}</span>
                </a>
            `)
            .join('')

        if (footer) {
            footer.innerHTML = `
                <a href="/login.html" class="nav-item">
                    <i class="fas fa-sign-out-alt"></i>
                    <span>Logout</span>
                </a>
            `
        }

        if (logoLink) {
            logoLink.style.cursor = 'pointer'
            logoLink.onclick = () => {
                window.location.href = getPassengerRoute('dashboard.html')
            }
        }
    }

    function attachLogoutHandlers() {
        qsa('a[href="login.html"], a[href="/login.html"]').forEach((link) => {
            link.addEventListener('click', async (event) => {
                if (!api?.isAuthenticated()) return
                event.preventDefault()
                try {
                    await api.logout()
                } catch (error) {
                    console.warn('Logout failed:', error)
                }
                window.location.href = '/login.html'
            })
        })
    }

    function renderSearchTopActions() {
        const container = $('searchTopActions')
        if (!container) return

        const isAuthenticated = Boolean(api?.isAuthenticated())
        if (!isAuthenticated) {
            container.innerHTML = `
                <a href="/" class="btn btn-outline">Back Home</a>
                <a href="/login.html" class="btn btn-primary">Login / Register</a>
            `
            return
        }

        const displayName = state.user?.first_name || state.user?.username || 'Account'
        container.innerHTML = `
            <a href="/" class="btn btn-outline">Back Home</a>
            <a href="${getPassengerRoute('dashboard.html')}" class="btn btn-outline">${escapeHtml(displayName)} Dashboard</a>
            <a href="/login.html" class="btn btn-primary">Logout</a>
        `
        attachLogoutHandlers()
    }

    async function bootstrapSession() {
        if (!api || !api.isAuthenticated()) return false

        try {
            state.user = await api.getProfile()
        } catch (error) {
            state.user = api.getCurrentUser()
            if (!state.user) {
                console.error('Failed to load profile:', error)
                return false
            }
        }

        try {
            state.membership = await api.getMembershipDetails()
        } catch (error) {
            console.warn('Membership details unavailable:', error)
        }

        try {
            const notificationData = await api.getNotifications()
            state.notifications = getNotificationPayload(notificationData)
            updateNotificationBadges(notificationData?.unread_count || 0)
        } catch (error) {
            console.warn('Notifications unavailable:', error)
            updateNotificationBadges(0)
        }

        updateUserShell()
        renderPassengerSidebar()
        attachLogoutHandlers()
        renderSearchTopActions()
        return true
    }

    function ensureAuthenticated(pageName) {
        if (!protectedPages.has(pageName)) return true
        if (api?.isAuthenticated()) return true
        window.location.href = '/login.html'
        return false
    }

    function formatBusType(value) {
        return String(value || '')
            .replace(/_/g, ' ')
            .replace(/\b\w/g, (char) => char.toUpperCase())
    }

    function sanitizeSvgText(value, fallback = '') {
        return String(value || fallback || '')
            .replace(/[&<>"']/g, '')
            .slice(0, 42)
    }

    function buildBusImageDataUri(title, subtitle) {
        const images = [
            '/static/images/bus1.png',
            '/static/images/bus2.png',
            '/static/images/bus3.png'
        ]
        // Use a simple hash of the title to consistently pick the same image for the same bus
        let hash = 0
        const str = String(title || '')
        for (let i = 0; i < str.length; i++) {
            hash = str.charCodeAt(i) + ((hash << 5) - hash)
        }
        const index = Math.abs(hash) % images.length
        return images[index]
    }

    function getBusImageForSchedule(scheduleLike) {
        const busLike = scheduleLike?.bus || scheduleLike || {}
        const routeLike = busLike.route || scheduleLike?.route || {}
        const title = busLike.agency?.name || busLike.bus_number || 'SmartBus'
        const subtitle = `${routeLike.source || 'Origin'} to ${routeLike.destination || 'Destination'}`
        return buildBusImageDataUri(title, subtitle)
    }

    function buildLoginRedirectUrl(redirectTarget) {
        return `/login.html?redirect=${encodeURIComponent(redirectTarget)}`
    }

    function buildSearchPageUrl(source = '', destination = '', journeyDate = '') {
        const params = new URLSearchParams()
        if (source) params.set('source', source)
        if (destination) params.set('destination', destination)
        if (journeyDate) params.set('journey_date', journeyDate)
        const query = params.toString()
        return `${getPassengerRoute('search.html')}${query ? `?${query}` : ''}`
    }

    function sortBookingsByDeparture(bookings) {
        return [...(bookings || [])].sort((left, right) => {
            return new Date(right?.schedule?.departure_time || 0).getTime() - new Date(left?.schedule?.departure_time || 0).getTime()
        })
    }

    function getBookingPageMode(pageName = getPageName()) {
        if (pageName === 'upcoming-trips.html') return 'upcoming'
        if (pageName === 'booking-history.html') return 'history'
        if (pageName === 'cancellation.html') return 'cancellation'
        return 'all'
    }

    function normalizeRouteKey(source, destination) {
        return `${String(source || '').trim().toLowerCase()}__${String(destination || '').trim().toLowerCase()}`
    }

    function deriveSavedRoutes(bookings) {
        const routeMap = new Map()
        ;(bookings || []).forEach((booking) => {
            const route = booking?.schedule?.bus?.route || {}
            const source = String(route.source || '').trim()
            const destination = String(route.destination || '').trim()
            if (!source || !destination) return
            const key = normalizeRouteKey(source, destination)
            const existing = routeMap.get(key) || {
                source,
                destination,
                bookingCount: 0,
                seatsBooked: 0,
                lastTravelDate: '',
                latestBookingId: '',
            }
            existing.bookingCount += 1
            existing.seatsBooked += Array.isArray(booking.seat_numbers) ? booking.seat_numbers.length : 0
            existing.latestBookingId = booking.id
            const departure = booking?.schedule?.departure_time || ''
            if (!existing.lastTravelDate || new Date(departure) > new Date(existing.lastTravelDate)) {
                existing.lastTravelDate = departure
            }
            routeMap.set(key, existing)
        })

        return Array.from(routeMap.values()).sort((left, right) => {
            if (right.bookingCount !== left.bookingCount) {
                return right.bookingCount - left.bookingCount
            }
            return new Date(right.lastTravelDate || 0).getTime() - new Date(left.lastTravelDate || 0).getTime()
        })
    }

    function hydrateSavedRoutes(payload) {
        const manualRoutes = Array.isArray(payload?.saved_routes) ? payload.saved_routes : []
        const derivedRoutes = deriveSavedRoutes(state.bookings || [])
        const routeMap = new Map()

        manualRoutes.forEach((route) => {
            const key = normalizeRouteKey(route.source, route.destination)
            routeMap.set(key, {
                ...route,
                bookingCount: Number(route.booking_count || 0),
                seatsBooked: Number(route.seats_booked || 0),
                lastTravelDate: route.last_travel_date || '',
                isManual: true,
            })
        })

        derivedRoutes.forEach((route) => {
            const key = normalizeRouteKey(route.source, route.destination)
            const existing = routeMap.get(key)
            if (existing) {
                routeMap.set(key, {
                    ...existing,
                    bookingCount: Math.max(Number(existing.bookingCount || 0), Number(route.bookingCount || 0)),
                    seatsBooked: Math.max(Number(existing.seatsBooked || 0), Number(route.seatsBooked || 0)),
                    lastTravelDate: existing.lastTravelDate || route.lastTravelDate,
                })
                return
            }
            routeMap.set(key, {
                ...route,
                isManual: false,
            })
        })

        return Array.from(routeMap.values()).sort((left, right) => {
            if (Number(right.bookingCount || 0) !== Number(left.bookingCount || 0)) {
                return Number(right.bookingCount || 0) - Number(left.bookingCount || 0)
            }
            return new Date(right.lastTravelDate || 0).getTime() - new Date(left.lastTravelDate || 0).getTime()
        })
    }

    function getSavedRouteRecord(source, destination) {
        const key = normalizeRouteKey(source, destination)
        return (state.savedRoutes || []).find((route) => normalizeRouteKey(route.source, route.destination) === key) || null
    }

    async function loadSavedRoutesState() {
        if (!api?.isAuthenticated()) {
            state.savedRoutes = deriveSavedRoutes(state.bookings || [])
            return state.savedRoutes
        }

        try {
            const payload = await api.getSavedRoutes()
            state.savedRoutes = hydrateSavedRoutes(payload)
        } catch (error) {
            console.warn('Saved routes unavailable:', error)
            state.savedRoutes = deriveSavedRoutes(state.bookings || [])
        }
        return state.savedRoutes
    }

    function renderEmptyState(icon, message, note = '') {
        return `
            <div class="passenger-empty-state">
                <i class="fas ${icon}"></i>
                <div>${escapeHtml(message)}</div>
                ${note ? `<p style="margin-top: 8px;">${escapeHtml(note)}</p>` : ''}
            </div>
        `
    }

    function seatSortValue(left, right) {
        const leftNumber = Number(String(left.seat_number || '').replace(/\D/g, ''))
        const rightNumber = Number(String(right.seat_number || '').replace(/\D/g, ''))
        if (Number.isNaN(leftNumber) || Number.isNaN(rightNumber)) {
            return String(left.seat_number || '').localeCompare(String(right.seat_number || ''))
        }
        return leftNumber - rightNumber
    }

    function renderDashboardAlerts() {
        const container = $('dashboardAlertsContainer')
        if (!container) return

        const topNotifications = state.notifications.slice(0, 3)
        if (!topNotifications.length) {
            container.innerHTML = renderEmptyState('fa-bell', 'No notifications yet', 'Booking updates, fare alerts, and location reminders will appear here.')
            return
        }

        container.innerHTML = topNotifications
            .map((notification) => {
                const typeLabel = String(notification.notification_type || 'alert')
                    .replace(/_/g, ' ')
                    .replace(/\b\w/g, (char) => char.toUpperCase())
                const badgeType = notification.is_read ? 'info' : notification.notification_type === 'location_reminder' ? 'success' : 'warning'
                return `
                    <article class="reminder-card">
                        <div class="collection-item-top">
                            <h3>${escapeHtml(notification.title)}</h3>
                            <span class="status-pill ${badgeType}">${escapeHtml(typeLabel)}</span>
                        </div>
                        <p>${escapeHtml(notification.message)}</p>
                        <div class="collection-item-actions">
                            <span class="collection-item-meta">${formatDate(notification.created_at)} • ${formatTime(notification.created_at)}</span>
                            ${notification.is_read ? '' : `<button class="btn btn-outline" onclick="markRead('${escapeHtml(notification.id)}')">Mark as read</button>`}
                        </div>
                    </article>
                `
            })
            .join('')
    }

    function renderForecastChart(values) {
        const canvas = $('demandForecastChart')
        if (!canvas || !window.Chart) return

        new window.Chart(canvas, {
            type: 'line',
            data: {
                labels: values.map((_, index) => {
                    const date = new Date()
                    date.setDate(date.getDate() + index + 1)
                    return date.toLocaleDateString('en-IN', { weekday: 'short' })
                }),
                datasets: [
                    {
                        label: 'Predicted Demand',
                        data: values,
                        borderColor: '#1A3E7A',
                        backgroundColor: 'rgba(26, 62, 122, 0.14)',
                        fill: true,
                        tension: 0.35,
                    },
                ],
            },
            options: {
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true } },
            },
        })
    }

    function renderDashboardTripStack(containerId, bookings, emptyMessage, emptyNote = '') {
        const container = $(containerId)
        if (!container) return

        if (!(bookings || []).length) {
            container.innerHTML = renderEmptyState('fa-route', emptyMessage, emptyNote)
            return
        }

        container.innerHTML = bookings
            .slice(0, 3)
            .map((booking) => {
                const route = booking?.schedule?.bus?.route || {}
                const status = String(booking.booking_status || 'confirmed').toLowerCase()
                const statusType =
                    status === 'completed'
                        ? 'success'
                        : status === 'cancelled'
                            ? 'danger'
                            : 'info'
                const seats = Array.isArray(booking.seat_numbers) ? booking.seat_numbers.join(', ') : '-'
                return `
                    <article class="collection-item">
                        <div class="collection-item-top">
                            <div class="collection-item-route">
                                <i class="fas fa-location-arrow"></i>
                                <span>${escapeHtml(route.source || '')} to ${escapeHtml(route.destination || '')}</span>
                            </div>
                            <span class="status-pill ${statusType}">${escapeHtml(status.replace(/\b\w/g, (char) => char.toUpperCase()))}</span>
                        </div>
                        <p class="collection-item-meta">${escapeHtml(booking.schedule?.bus?.agency?.name || booking.schedule?.bus?.bus_number || 'Bus')}</p>
                        <div class="route-pill-row">
                            <span class="route-pill"><i class="fas fa-clock"></i> ${formatDate(booking.schedule?.departure_time)} • ${formatTime(booking.schedule?.departure_time)}</span>
                            <span class="route-pill"><i class="fas fa-couch"></i> ${escapeHtml(seats)}</span>
                        </div>
                        <div class="collection-item-actions">
                            <span class="collection-item-meta">Fare ${formatCurrency(booking.final_price || 0)}</span>
                            <a href="${getPassengerRoute(status === 'confirmed' ? 'upcoming-trips.html' : 'booking-history.html')}" class="btn btn-outline">Open</a>
                        </div>
                    </article>
                `
            })
            .join('')
    }

    function renderDashboardSavedRoutes(savedRoutes) {
        const container = $('dashboardSavedRoutesContainer')
        if (!container) return

        if (!savedRoutes.length) {
            container.innerHTML = renderEmptyState('fa-map-marked-alt', 'No saved routes yet', 'Once you complete bookings, your top routes will appear here for faster rebooking.')
            return
        }

        container.innerHTML = savedRoutes
            .slice(0, 4)
            .map((route) => `
                <article class="saved-route-card">
                    <div class="saved-route-meta">
                        <span class="route-pill"><i class="fas fa-map-pin"></i> Frequent</span>
                        <span class="collection-item-meta">${escapeHtml(route.bookingCount)} bookings</span>
                    </div>
                    <h3>${escapeHtml(route.source)} to ${escapeHtml(route.destination)}</h3>
                    <p>Booked ${escapeHtml(route.seatsBooked)} seats across your recent trips on this corridor.</p>
                    <div class="collection-item-actions" style="margin-top: 18px;">
                        <span class="collection-item-meta">${route.lastTravelDate ? `Last trip ${formatDate(route.lastTravelDate)}` : 'Recent route'}</span>
                        <a class="btn btn-outline" href="${buildSearchPageUrl(route.source, route.destination)}">Search Again</a>
                    </div>
                </article>
            `)
            .join('')
    }

    function renderDashboardFavoriteBus(favoriteBus) {
        const container = $('dashboardFavoriteBusContainer')
        if (!container) return

        if (!favoriteBus?.bus_number) {
            container.innerHTML = renderEmptyState('fa-star', 'No favorite bus yet', 'Open bus details pages and your most viewed bus will appear here automatically.')
            return
        }

        container.innerHTML = `
            <article class="collection-item">
                <div class="collection-item-top">
                    <span class="route-pill"><i class="fas fa-star"></i> Most Viewed</span>
                    <span class="collection-item-meta">${escapeHtml(String(favoriteBus.view_count || 0))} views</span>
                </div>
                <h3 class="collection-item-title">${escapeHtml(favoriteBus.agency_name || favoriteBus.bus_number)}</h3>
                <div class="collection-item-route">
                    <i class="fas fa-route"></i>
                    <span>${escapeHtml(favoriteBus.source || '')} to ${escapeHtml(favoriteBus.destination || '')}</span>
                </div>
                <p class="collection-item-meta">${escapeHtml(favoriteBus.bus_number || '')}${favoriteBus.last_viewed_at ? ` • Last viewed ${escapeHtml(formatDate(favoriteBus.last_viewed_at))}` : ''}</p>
            </article>
        `
    }

    function renderDashboardRecommendations(recommendations) {
        const container = $('dashboardRecommendedBusesContainer')
        if (!container) return

        const orderedRecommendations = [...(recommendations || [])].sort((left, right) => {
            const leftViews = Number(getFavoriteBusMeta(left).view_count || 0)
            const rightViews = Number(getFavoriteBusMeta(right).view_count || 0)
            if (rightViews !== leftViews) return rightViews - leftViews
            return new Date(left?.departure_time || 0) - new Date(right?.departure_time || 0)
        })

        if (!orderedRecommendations.length) {
            container.innerHTML = renderEmptyState('fa-bus', 'No recommendations available right now', 'Search any route to see live schedules and AI-adjusted fares.')
            return
        }

        container.innerHTML = orderedRecommendations
            .slice(0, 4)
            .map((item) => {
                const route = item?.bus?.route || {}
                const amenities = (item?.bus?.amenities || []).slice(0, 3)
                const favoriteBus = getFavoriteBusMeta(item)
                return `
                    <article class="recommendation-card">
                        <img src="${getBusImageForSchedule(item)}" alt="${escapeHtml(item?.bus?.bus_number || 'Bus')}" class="recommendation-image">
                        <div class="recommendation-meta">
                            <span class="status-pill info">${escapeHtml(window.getDemandLevelBadge?.(item.demand_level) || item.demand_level || 'Live')}</span>
                            <span class="collection-item-meta">${escapeHtml(String(item.available_seats ?? 0))} seats</span>
                        </div>
                        <h3>${escapeHtml(item?.bus?.agency?.name || item?.bus?.bus_number || 'Bus Service')}</h3>
                        <p>${escapeHtml(route.source || '')} to ${escapeHtml(route.destination || '')}</p>
                        <div class="service-pill-row" style="margin-top: 14px;">
                            ${favoriteBus.is_favorite ? `<span class="service-pill"><i class="fas fa-star"></i> Favorite bus • ${escapeHtml(String(favoriteBus.view_count || 0))} views</span>` : ''}
                            ${amenities.length ? amenities.map((amenity) => `<span class="service-pill">${escapeHtml(amenity)}</span>`).join('') : '<span class="service-pill">Standard service</span>'}
                        </div>
                        <div class="collection-item-actions" style="margin-top: 18px;">
                            <span class="collection-item-meta">${formatTime(item.departure_time)} • ${formatCurrency(item.current_price || item.base_price || 0)}</span>
                            <a class="btn btn-outline" href="${getBusDetailPath(item.id)}">View Bus</a>
                        </div>
                    </article>
                `
            })
            .join('')
    }

    async function toggleSavedRoute(source, destination, routeId = '', triggerElement = null) {
        if (!api?.isAuthenticated()) {
            window.location.href = buildLoginRedirectUrl(window.location.pathname + window.location.search)
            return
        }

        const existingRoute = getSavedRouteRecord(source, destination)
        if (triggerElement) {
            triggerElement.disabled = true
        }

        try {
            if (existingRoute?.id) {
                await api.deleteSavedRoute(existingRoute.id)
                state.savedRoutes = (state.savedRoutes || []).filter((route) => String(route.id || '') !== String(existingRoute.id))
                showAlert('Route removed from your saved routes.', 'success')
            } else {
                const response = await api.saveRoute({
                    source,
                    destination,
                    route_id: routeId || null,
                })
                const newRoute = response?.saved_route
                if (newRoute) {
                    state.savedRoutes = [newRoute, ...(state.savedRoutes || []).filter((route) => normalizeRouteKey(route.source, route.destination) !== normalizeRouteKey(source, destination))]
                } else {
                    await loadSavedRoutesState()
                }
                showAlert('Route saved successfully.', 'success')
            }
        } catch (error) {
            showAlert(error.message || 'Unable to update saved route.', 'danger')
        } finally {
            if (triggerElement) {
                triggerElement.disabled = false
            }
        }
    }

    async function initDashboardPage() {
        const [stats, bookings, upcomingResponse, featuredSchedules] = await Promise.all([
            api.getUserStats(),
            api.getUserBookings(),
            api.getUpcomingTrips(),
            api.getFeaturedSchedules(4),
        ])
        const name = getFullName()
        const sortedBookings = sortBookingsByDeparture(Array.isArray(bookings) ? bookings : [])
        const upcomingTrips = Array.isArray(upcomingResponse?.upcoming_trips) ? upcomingResponse.upcoming_trips : []
        state.bookings = sortedBookings
        const savedRoutes = await loadSavedRoutesState()

        const hour = new Date().getHours()
        let greeting = 'Welcome back'
        if (hour < 12) greeting = 'Good Morning'
        else if (hour < 17) greeting = 'Good Afternoon'
        else greeting = 'Good Evening'

        if ($('dashboard-welcome-title')) $('dashboard-welcome-title').textContent = `${greeting}, ${name.split(' ')[0]}`
        if ($('dashboard-welcome-subtitle')) {
            $('dashboard-welcome-subtitle').textContent = `You have ${stats.upcoming_trips ?? 0} upcoming trips, ${stats.loyalty_points ?? 0} loyalty points, and live route alerts waiting for you.`
        }
        if ($('dashboard-total-bookings')) $('dashboard-total-bookings').textContent = String(stats.total_bookings ?? 0)
        if ($('dashboard-upcoming-trips')) $('dashboard-upcoming-trips').textContent = String(stats.upcoming_trips ?? 0)
        if ($('dashboard-loyalty-points')) $('dashboard-loyalty-points').textContent = String(stats.loyalty_points ?? 0)
        if ($('dashboard-saved-routes')) $('dashboard-saved-routes').textContent = String(stats.saved_routes ?? 0)
        if ($('dashboard-favorite-buses')) $('dashboard-favorite-buses').textContent = String(stats.favorite_buses ?? 0)

        renderForecastChart(Array.isArray(stats.demand_forecast) ? stats.demand_forecast : [])
        renderDashboardAlerts()
        renderDashboardTripStack(
            'dashboardUpcomingTripsContainer',
            upcomingTrips,
            'No upcoming trips yet',
            'Search a route and book a bus to see it here.'
        )
        renderDashboardTripStack(
            'dashboardRecentBookingsContainer',
            sortedBookings,
            'No recent bookings yet',
            'Your latest confirmed, completed, or cancelled bookings will appear here.'
        )
        renderDashboardFavoriteBus(stats.top_favorite_bus || null)
        renderDashboardSavedRoutes(savedRoutes || [])
        renderDashboardRecommendations(Array.isArray(featuredSchedules?.featured_buses) ? featuredSchedules.featured_buses : [])
    }

    function uniqueRouteOptions(routes) {
        const cities = new Set()
        ;(routes || []).forEach((route) => {
            if (route.source) cities.add(route.source)
            if (route.destination) cities.add(route.destination)
        })
        return Array.from(cities).sort((a, b) => a.localeCompare(b))
    }

    function getDepartureBucket(dateString) {
        const hour = new Date(dateString).getHours()
        if (hour >= 5 && hour < 12) return 'morning'
        if (hour >= 12 && hour < 17) return 'afternoon'
        if (hour >= 17 && hour < 21) return 'evening'
        return 'night'
    }

    function busMatchesAmenity(bus, amenity) {
        const normalizedAmenity = String(amenity || '').toLowerCase()
        const amenities = Array.isArray(bus.bus?.amenities) ? bus.bus.amenities.map((item) => String(item).toLowerCase()) : []
        if (normalizedAmenity === 'ac') {
            return String(bus.bus?.bus_type || '').toLowerCase().includes('ac')
        }
        return amenities.some((item) => item === normalizedAmenity)
    }

    function getActiveSearchFilters() {
        return {
            busType: $('filterBusType')?.value || '',
            minSeats: Number($('filterMinSeats')?.value || 0),
            womenPriorityOnly: Boolean($('filterWomenPriority')?.checked),
            departureSlots: qsa('.filter-departure:checked').map((input) => input.value),
            amenities: qsa('.filter-amenity:checked').map((input) => input.value),
        }
    }

    function applySearchFilters() {
        if (!state.searchResults.length && !state.searchCriteria) {
            return
        }

        const filters = getActiveSearchFilters()
        const filteredResults = (state.searchResults || []).filter((bus) => {
            if (filters.busType && String(bus.bus?.bus_type || '') !== filters.busType) {
                return false
            }

            if (filters.minSeats && Number(bus.available_seats || 0) < filters.minSeats) {
                return false
            }

            if (filters.womenPriorityOnly && !Boolean(bus.women_priority?.is_available)) {
                return false
            }

            if (filters.departureSlots.length) {
                const slot = getDepartureBucket(bus.departure_time)
                if (!filters.departureSlots.includes(slot)) {
                    return false
                }
            }

            if (filters.amenities.length) {
                const hasEveryAmenity = filters.amenities.every((amenity) =>
                    busMatchesAmenity(bus, amenity)
                )
                if (!hasEveryAmenity) {
                    return false
                }
            }

            return true
        })

        renderSearchResults(filteredResults, state.searchCriteria)
    }

    function dedupeSearchResults(results) {
        const seen = new Set()
        const uniqueResults = []

        ;(Array.isArray(results) ? results : []).forEach((bus) => {
            const key = [
                String(bus?.bus?.id || bus?.bus?.bus_number || ''),
                String(bus?.departure_time || ''),
                String(bus?.arrival_time || ''),
            ].join('|')
            if (seen.has(key)) return
            seen.add(key)
            uniqueResults.push(bus)
        })

        return uniqueResults
    }

    function bindSearchFilters() {
        qsa('.search-filter-input').forEach((input) => {
            input.addEventListener('change', applySearchFilters)
        })

        $('filterBusType')?.addEventListener('change', applySearchFilters)
        $('filterMinSeats')?.addEventListener('change', applySearchFilters)

        $('clearSearchFilters')?.addEventListener('click', () => {
            qsa('.search-filter-input').forEach((input) => {
                input.checked = false
            })
            if ($('filterBusType')) $('filterBusType').value = ''
            if ($('filterMinSeats')) $('filterMinSeats').value = '0'
            applySearchFilters()
        })
    }

    function renderSearchResults(buses, searchCriteria) {
        const container = $('searchResultsContainer') || qs('.results-container')
        const heading = $('search-results-heading')
        if (!container) return

        const items = Array.isArray(buses) ? buses : []
        if (heading) {
            heading.textContent = items.length
                ? `Search Results (${items.length} Buses Found)`
                : `Search Results${searchCriteria ? ` for ${searchCriteria.source} to ${searchCriteria.destination}` : ''}`
        }

        if (!items.length) {
            container.innerHTML = `
                <div class="bus-result-card low-demand-card">
                    <div>
                        <h4 style="margin-bottom: 8px;">No buses found</h4>
                        <p style="color: var(--text-muted);">Try another route or date to view live schedules.</p>
                    </div>
                </div>
            `
            return
        }

        container.innerHTML = items
            .map((bus) => {
                const route = bus.bus?.route || {}
                const agency = bus.bus?.agency || {}
                const demandCss = getDemandCss(bus.demand_level)
                const occupancy = Math.round(Number(bus.occupancy_rate || 0))
                const amenities = (bus.bus?.amenities || []).slice(0, 4)
                const busImage = getBusImageForSchedule(bus)
                const favoriteBus = getFavoriteBusMeta(bus)
                const womenPriorityLabel = bus.women_priority?.is_available
                    ? `${bus.women_priority.pink_seat_count} pink seats`
                    : 'Standard seat access'
                const savedRoute = getSavedRouteRecord(route.source, route.destination)
                const pricingLabels = renderPricingReasonBadges(bus.pricing_preview || bus, {
                    requestedSeats: Number(state.searchCriteria?.passengers || 1),
                })
                return `
                    <article class="bus-result-card ${demandCss}-demand-card">
                        <div class="bus-visual" style="border-radius: 12px; overflow: hidden; height: 100px; width: 150px; flex-shrink: 0;">
                            <img src="${busImage}" alt="${escapeHtml(agency.name || bus.bus?.bus_number || 'Bus image')}" style="width: 100%; height: 100%; object-fit: cover;">
                        </div>
                        <div class="bus-info">
                            <div class="demand-tag demand-${demandCss}">${escapeHtml(window.getDemandLevelBadge?.(bus.demand_level) || bus.demand_level || 'Live')}</div>
                            <h2>${escapeHtml(agency.name || bus.bus?.bus_number || 'Bus Service')}</h2>
                            <p>${escapeHtml(bus.bus?.bus_number || '')} • ${escapeHtml(formatBusType(bus.bus?.bus_type))}</p>
                            <div class="timeline-block" style="margin-top: 16px;">
                                <strong>${formatTime(bus.departure_time)}</strong>
                                <span style="color: var(--text-muted);">${escapeHtml(route.source || '')} to ${escapeHtml(route.destination || '')}</span>
                                <strong>${formatTime(bus.arrival_time)}</strong>
                            </div>
                            <div class="amenity-list" style="margin-top: 16px;">
                                ${favoriteBus.is_favorite ? `<span class="amenity-tag"><i class="fas fa-star"></i> Favorite bus • ${escapeHtml(String(favoriteBus.view_count || 0))} views</span>` : ''}
                                ${amenities.length ? amenities.map((amenity) => `<span class="amenity-tag">${escapeHtml(amenity)}</span>`).join('') : '<span class="amenity-tag">Standard service</span>'}
                            </div>
                        </div>
                        <div class="availability-info">
                            <h4>${escapeHtml(String(bus.available_seats ?? 0))} seats</h4>
                            <p style="color: var(--text-muted); margin: 10px 0;">${escapeHtml(String(bus.stops_count ?? 0))} stops listed</p>
                            <p style="color: var(--text-muted); margin: 0 0 10px;">${escapeHtml(womenPriorityLabel)}</p>
                            <div class="progress-bar-container">
                                <div class="progress-bar" style="width:${Math.max(0, Math.min(100, occupancy))}%; background:${demandCss === 'high' ? '#E74C3C' : demandCss === 'med' ? '#F39C12' : '#2ECC71'};"></div>
                            </div>
                            <small style="display:block; margin-top:8px; color: var(--text-muted);">${occupancy}% occupied</small>
                        </div>
                        <div class="price-info">
                            <div class="price-badge">${formatCurrency(bus.current_price || bus.base_price)}</div>
                            <p style="margin-top:8px; color: var(--text-muted);">Base fare ${formatCurrency(bus.base_price)}</p>
                            ${pricingLabels ? `<div class="pricing-label-row" style="justify-content:flex-end;">${pricingLabels}</div>` : ''}
                            <button class="btn btn-outline save-route-btn" data-route-source="${escapeHtml(route.source || '')}" data-route-destination="${escapeHtml(route.destination || '')}" data-route-id="${escapeHtml(route.id || '')}" style="margin-top: 12px;">
                                ${savedRoute?.id ? 'Saved Route' : 'Save Route'}
                            </button>
                            <button class="btn btn-primary select-btn" data-schedule-id="${escapeHtml(bus.id)}" style="margin-top: 18px;">View Bus Details</button>
                        </div>
                    </article>
                `
            })
            .join('')

        qsa('.select-btn', container).forEach((button) => {
            button.addEventListener('click', () => {
                setStoredBookingDraft({
                    search: searchCriteria,
                    schedule_id: button.dataset.scheduleId,
                })
                window.location.href = getBusDetailPath(button.dataset.scheduleId)
            })
        })

        qsa('.save-route-btn', container).forEach((button) => {
            button.addEventListener('click', async () => {
                await toggleSavedRoute(
                    button.dataset.routeSource,
                    button.dataset.routeDestination,
                    button.dataset.routeId,
                    button
                )
                applySearchFilters()
            })
        })
    }

    async function initSearchPage() {
        const sourceSelect = $('sourceSelect')
        const destinationSelect = $('destinationSelect')
        const travelDate = $('travelDate')
        const searchButton = $('searchButton')
        const searchForm = $('routeSearchForm')
        if (!sourceSelect || !destinationSelect || !travelDate || !searchButton) return

        await loadSavedRoutesState()

        let cities = []
        try {
            const placePayload = await api.getPlaceOptions()
            cities = Array.isArray(placePayload?.places) ? placePayload.places : []
        } catch (error) {
            cities = []
        }
        if (!cities.length) {
            const routePayload = await api.getRoutes()
            cities = uniqueRouteOptions(routePayload?.routes || [])
        }
        bindSearchFilters()

        const options = cities.map((city) => `<option value="${escapeHtml(city)}">${escapeHtml(city)}</option>`).join('')
        sourceSelect.innerHTML = `<option value="">Choose Origin</option>${options}`
        destinationSelect.innerHTML = `<option value="">Choose Destination</option>${options}`

        const today = new Date().toISOString().split('T')[0]
        travelDate.min = today
        travelDate.value = today

        const urlParams = new URLSearchParams(window.location.search)
        if (urlParams.get('source')) sourceSelect.value = urlParams.get('source')
        if (urlParams.get('destination')) destinationSelect.value = urlParams.get('destination')
        if (urlParams.get('journey_date')) travelDate.value = urlParams.get('journey_date')
        if (urlParams.get('date')) travelDate.value = urlParams.get('date')

        const guestNotice = $('publicSearchNotice')
        if (guestNotice) {
            if (api?.isAuthenticated()) {
                guestNotice.style.display = 'none'
            } else {
                guestNotice.style.display = 'flex'
                guestNotice.innerHTML = `
                    <i class="fas fa-route"></i>
                    <div>
                        <strong>Browse before login</strong>
                        <p style="margin-top:6px; color: var(--text-muted);">You can search routes and open bus details now. We will ask you to log in only when you are ready to book.</p>
                    </div>
                `
            }
        }

        async function runSearch() {
            const source = sourceSelect.value
            const destination = destinationSelect.value
            const date = travelDate.value

            if (!source || !destination || !date) {
                showAlert('Please choose source, destination, and travel date.', 'warning')
                return
            }

            const nextUrl = new URL(window.location.href)
            nextUrl.searchParams.set('source', source)
            nextUrl.searchParams.set('destination', destination)
            nextUrl.searchParams.set('journey_date', date)
            window.history.replaceState({}, '', nextUrl)

            searchButton.disabled = true
            searchButton.textContent = 'Searching...'
            try {
                const response = await api.searchBuses(source, destination, date, 1)
                state.searchResults = dedupeSearchResults(response?.buses)
                state.searchCriteria = response?.search_criteria || { source, destination, date }
                applySearchFilters()
            } catch (error) {
                state.searchResults = []
                state.searchCriteria = { source, destination, date }
                applySearchFilters()
                showAlert(error.message || 'Unable to search buses right now.', 'warning')
            } finally {
                searchButton.disabled = false
                searchButton.textContent = 'Search'
            }
        }

        searchButton.addEventListener('click', runSearch)
        if (searchForm) {
            searchForm.addEventListener('submit', (event) => {
                event.preventDefault()
                runSearch()
            })
        }

        if (
            sourceSelect.value &&
            destinationSelect.value &&
            (urlParams.get('source') || urlParams.get('destination') || urlParams.get('journey_date') || urlParams.get('date'))
        ) {
            runSearch()
        }
    }

    function getSeatRows() {
        const pinkSeatNumbers = new Set((state.schedule?.women_priority?.pink_seat_numbers || []).map(String));
        const womanOccupiedNumbers = new Set((state.schedule?.women_priority?.booked_women_seat_numbers || []).map(String));
        const dynamicPinkNumbers = new Set((state.schedule?.women_priority?.dynamic_pink_seat_numbers || []).map(String));

        const configuredSeats = (state.schedule?.seat_map || []).map((seat) => {
            const seatNumber = String(seat.seat_number);
            const isOccupied = Boolean(seat.is_occupied);
            const isSeatMarkedPink = Boolean(seat.is_pink_seat);
            const isWomanOccupied = Boolean(seat.is_woman_occupied) || womanOccupiedNumbers.has(seatNumber) || (isOccupied && isSeatMarkedPink && !Boolean(seat.male_restricted));
            const isDynamic = Boolean(seat.is_dynamic_women_only) || dynamicPinkNumbers.has(seatNumber);
            const isPink = isSeatMarkedPink || pinkSeatNumbers.has(seatNumber) || isWomanOccupied || isDynamic;

            return {
                ...seat,
                seat_number: seatNumber,
                is_woman_occupied: isWomanOccupied,
                is_dynamic_women_only: isDynamic,
                is_pink_seat: isPink,
                seat_type: isPink ? 'ladies_only' : (seat.seat_type || 'standard'),
                male_restricted: Boolean(seat.male_restricted) || (isDynamic && !isOccupied),
                restriction_reason:
                    seat.restriction_reason ||
                    (isDynamic
                        ? 'This seat is reserved because a female passenger is seated nearby. Male passengers cannot book this seat.'
                        : ''),
                women_only_reason:
                    seat.women_only_reason ||
                    (isDynamic
                        ? 'Nearby seat reserved as women-only for safety'
                        : (isWomanOccupied ? 'Seat booked by a female passenger' : (isPink ? 'Reserved for women' : ''))),
            };
        })
        if (configuredSeats.length) {
            const grouped = new Map()
            configuredSeats
                .sort((left, right) => {
                    if (left.row_number !== right.row_number) {
                        return Number(left.row_number || 0) - Number(right.row_number || 0)
                    }
                    return Number(left.column_number || 0) - Number(right.column_number || 0)
                })
                .forEach((seat) => {
                    const rowKey = String(seat.row_number ?? '0')
                    if (!grouped.has(rowKey)) grouped.set(rowKey, [])
                    grouped.get(rowKey).push(seat)
                })
            return Array.from(grouped.values())
        }

        return (window.generateSeatLayout?.(
            Number(state.schedule?.bus?.total_seats || 0),
            state.schedule?.occupied_seats || []
        ) || []).map((row) =>
            row.map((seat, index) => {
                const num = String(seat.number);
                const isPink = pinkSeatNumbers.has(num);
                const isDynamic = dynamicPinkNumbers.has(num);
                const isWomanOccupied = womanOccupiedNumbers.has(num);
                return {
                    seat_number: num,
                    seat_label: num,
                    is_occupied: seat.isOccupied,
                    row_number: 0,
                    column_number: index,
                    is_pink_seat: isPink || isDynamic || isWomanOccupied,
                    seat_type: (isPink || isDynamic || isWomanOccupied) ? 'ladies_only' : 'standard',
                    is_woman_occupied: isWomanOccupied,
                    is_dynamic_women_only: isDynamic,
                    male_restricted: isDynamic && !seat.isOccupied,
                    restriction_reason: isDynamic ? 'This seat is reserved because a female passenger is seated nearby. Male passengers cannot book this seat.' : '',
                    women_only_reason: isDynamic
                        ? 'Nearby seat reserved as women-only for safety'
                        : (isWomanOccupied ? 'Seat booked by a female passenger' : (isPink ? 'Reserved for women' : '')),
                };
            })
        )
    }

    function normalizeWomenPriorityState(schedule, user = state.user) {
        if (!schedule || !Array.isArray(schedule.seat_map)) return schedule

        const requestUser = user || (typeof api !== 'undefined' ? api.getCurrentUser() : null) || {}
        const isMaleUser = String(requestUser.gender || 'male').toLowerCase() !== 'female'

        const aggregatePinkNumbers = new Set((schedule.women_priority?.pink_seat_numbers || []).map(String))
        const aggregateBookedWomen = new Set((schedule.women_priority?.booked_women_seat_numbers || []).map(String))
        const aggregateDynamicPink = new Set((schedule.women_priority?.dynamic_pink_seat_numbers || []).map(String))

        const normalizedSeatMap = schedule.seat_map.map((seat) => {
            const seatNumber = String(seat.seat_number)
            const isOccupied = Boolean(seat.is_occupied)
            const isSeatMarkedPink = Boolean(seat.is_pink_seat)
            const isWomanOccupied = Boolean(seat.is_woman_occupied) || aggregateBookedWomen.has(seatNumber) || (isOccupied && isSeatMarkedPink && !Boolean(seat.male_restricted))
            const isDynamic = Boolean(seat.is_dynamic_women_only) || aggregateDynamicPink.has(seatNumber)
            const isPink = isSeatMarkedPink || aggregatePinkNumbers.has(seatNumber) || isWomanOccupied || isDynamic

            if (isPink) aggregatePinkNumbers.add(seatNumber)
            if (isWomanOccupied) aggregateBookedWomen.add(seatNumber)
            if (isDynamic) aggregateDynamicPink.add(seatNumber)

            return {
                ...seat,
                seat_number: seatNumber,
                is_woman_occupied: isWomanOccupied,
                is_dynamic_women_only: isDynamic,
                is_pink_seat: isPink,
                seat_type: isPink ? 'ladies_only' : (seat.seat_type || 'standard'),
                male_restricted: Boolean(seat.male_restricted) || (isDynamic && !isOccupied && isMaleUser),
                restriction_reason:
                    seat.restriction_reason ||
                    (isDynamic
                        ? 'This seat is reserved because a female passenger is seated nearby. Male passengers cannot book this seat.'
                        : ''),
                women_only_reason:
                    seat.women_only_reason ||
                    (isDynamic
                        ? 'Nearby seat reserved as women-only for safety'
                        : (isWomanOccupied ? 'Seat booked by a female passenger' : (isPink ? 'Reserved for women' : ''))),
            }
        })

        schedule.seat_map = normalizedSeatMap
        schedule.women_priority = {
            ...(schedule.women_priority || {}),
            pink_seat_count: aggregatePinkNumbers.size,
            is_available: aggregatePinkNumbers.size > 0,
            pink_seat_numbers: Array.from(aggregatePinkNumbers).sort(seatSortValue),
            booked_women_seat_numbers: Array.from(aggregateBookedWomen).sort(seatSortValue),
            dynamic_pink_seat_numbers: Array.from(aggregateDynamicPink).sort(seatSortValue),
        }
        return schedule
    }

    function updateSeatPricingUi() {
        const seatCount = state.selectedSeats.size
        const priceInfo = state.schedule?.pricing_preview || {}
        const perSeatBase = Number(priceInfo.base_price || state.schedule?.base_price || 0)
        const perSeatFinal = Number(priceInfo.final_price || state.schedule?.current_price || perSeatBase)
        const perSeatAdjustment = perSeatFinal - perSeatBase
        const totalBase = perSeatBase * seatCount
        const totalAdjustment = perSeatAdjustment * seatCount
        const totalFinal = perSeatFinal * seatCount
        const totalDiscount = Number(priceInfo.price_breakdown?.total_discount || 0) * seatCount

        if ($('selected-seats-list')) $('selected-seats-list').textContent = seatCount ? Array.from(state.selectedSeats).sort().join(', ') : 'None'
        if ($('pb-base')) $('pb-base').textContent = formatCurrency(totalBase)
        if ($('pb-demand')) $('pb-demand').textContent = `${totalAdjustment >= 0 ? '+' : '-'} ${formatCurrency(Math.abs(totalAdjustment))}`
        if ($('pb-total')) $('pb-total').textContent = formatCurrency(totalFinal)
        if ($('btn-proceed')) $('btn-proceed').disabled = !seatCount
        if ($('btn-pay')) $('btn-pay').disabled = !seatCount
        if ($('pricing-explanation-labels')) {
            $('pricing-explanation-labels').innerHTML = renderPricingReasonBadges(priceInfo, {
                requestedSeats: seatCount || Number(getStoredBookingDraft().selected_count || 1),
            })
        }

        const savingsRow = $('discount-row')
        if (savingsRow && $('pb-savings')) {
            savingsRow.style.display = totalDiscount > 0 ? 'flex' : 'none'
            $('pb-savings').textContent = `- ${formatCurrency(totalDiscount)}`
        }

        const membershipToggle = $('premium-toggle')
        if (membershipToggle) {
            const premiumText = membershipToggle.querySelector('p')
            const isPremium = String(state.user?.membership_type || '').toLowerCase() !== 'regular'
            membershipToggle.classList.toggle('active', isPremium)
            if (premiumText) {
                premiumText.textContent = isPremium
                    ? `${getMembershipLabel()} pricing is already included`
                    : 'Upgrade membership to unlock automatic fare discounts'
            }
        }

        const loyaltyToggle = $('loyalty-toggle')
        if (loyaltyToggle) {
            loyaltyToggle.classList.add('active')
            const loyaltyText = loyaltyToggle.querySelector('p')
            if (loyaltyText) {
                loyaltyText.textContent = state.loyalty
                    ? `This booking will add loyalty points to your balance of ${state.loyalty.current_balance || 0}`
                    : 'Loyalty balance is loading'
            }
        }
    }

    function syncBookingDraft() {
        if (!state.schedule) return
        const selectedSeats = Array.from(state.selectedSeats).sort()
        const priceInfo = state.schedule.pricing_preview || {}
        const perSeatFinal = Number(priceInfo.final_price || state.schedule.current_price || state.schedule.base_price || 0)
        
        // Collect dynamic passenger details from the DOM if present
        const pNames = qsa('.p-name-input').map(input => input.value.trim())
        const pAges = qsa('.p-age-input').map(input => input.value.trim())
        const pGenders = qsa('.p-gender-select').map(input => input.value)
        const fallbackGender = getKnownProfileGender()
        
        const contactEmail = $('p-contact-email')?.value?.trim()
        const contactPhone = $('p-contact-phone')?.value?.trim()

        const draft = {
            schedule_id: state.schedule.id,
            seat_numbers: selectedSeats,
            route: {
                source: state.schedule.bus?.route?.source,
                destination: state.schedule.bus?.route?.destination,
            },
            departure_time: state.schedule.departure_time,
            arrival_time: state.schedule.arrival_time,
            bus_name: state.schedule.bus?.agency?.name || state.schedule.bus?.bus_number,
            bus_number: state.schedule.bus?.bus_number,
            selected_count: selectedSeats.length,
            price_per_seat: perSeatFinal,
            total_price: perSeatFinal * selectedSeats.length,
            membership_type: state.user?.membership_type,
            
            // Primary passenger details (from first seat or fallback)
            passenger_name: pNames[0] || '',
            passenger_age: pAges[0] || '',
            passenger_gender: pGenders[0] || fallbackGender || '',
            passenger_email: contactEmail || '',
            passenger_phone: contactPhone || '',
            
            // Store all passenger data for potential multi-passenger UI support
            passengers: selectedSeats.map((seat, i) => ({
                seat_number: seat,
                name: pNames[i] || '',
                age: pAges[i] || '',
                gender: pGenders[i] || fallbackGender || ''
            }))
        }
        
        setStoredBookingDraft(draft)
        console.log('[Sync] Booking draft updated:', draft)
    }

    function renderSeatMap() {
        const seatGrid = $('seat-grid')
        if (!seatGrid) return

        // Inject pink / locked-pink seat CSS
        if (!$('pink-seat-styles')) {
            const style = document.createElement('style');
            style.id = 'pink-seat-styles';
            style.innerHTML = `
                /* Pink seat: static ladies-only */
                .seat.pink-seat { border-color: #ec4899 !important; color: #ec4899 !important; background: rgba(236,72,153,0.12) !important; }
                .seat.pink-seat.selected { background: #ec4899 !important; border-color: #ec4899 !important; color: white !important; }
                /* Locked-pink: nearby seat that males cannot book */
                .seat.male-restricted {
                    border: 2px dashed #ec4899 !important;
                    background: rgba(236,72,153,0.08) !important;
                    color: #ec4899 !important;
                    cursor: not-allowed !important;
                    position: relative;
                    opacity: 0.85;
                }
                .seat.male-restricted::after {
                    content: '🔒';
                    position: absolute;
                    top: -6px;
                    right: -6px;
                    font-size: 10px;
                    line-height: 1;
                }
                /* Woman-occupied */
                .seat.woman-occupied {
                    border-color: #ec4899 !important;
                    background: rgba(236,72,153,0.35) !important;
                    color: #ec4899 !important;
                    cursor: not-allowed !important;
                    opacity: 1 !important;
                }
                .seat.woman-occupied.pink-seat {
                    background: rgba(236,72,153,0.45) !important;
                    border-color: #db2777 !important;
                    opacity: 1 !important;
                }
                /* Fixed toast for seat restriction messages */
                #seat-toast {
                    position: fixed;
                    top: 80px;
                    left: 50%;
                    transform: translateX(-50%) translateY(-20px);
                    background: #fff0f6;
                    border: 2px solid #ec4899;
                    border-radius: 12px;
                    padding: 14px 20px;
                    font-size: 14px;
                    font-weight: 600;
                    color: #9D174D;
                    display: flex;
                    align-items: center;
                    gap: 10px;
                    box-shadow: 0 8px 24px rgba(236, 72, 153, 0.3);
                    z-index: 99999;
                    opacity: 0;
                    visibility: hidden;
                    transition: opacity 0.3s ease, transform 0.3s ease, visibility 0.3s;
                    max-width: 400px;
                    pointer-events: none;
                }
                #seat-toast.show {
                    opacity: 1;
                    visibility: visible;
                    transform: translateX(-50%) translateY(0);
                    pointer-events: auto;
                }
                /* Legend */
                .legend-pink { display: flex; align-items: center; gap: 8px; font-size: 13px; }
                .legend-pink .seat { border-color: #ec4899 !important; background: rgba(236, 72, 153, 0.1); width: 24px; height: 24px; border-radius: 6px; }
                .legend-locked { display: flex; align-items: center; gap: 8px; font-size: 13px; }
                .legend-locked .seat { border: 2px dashed #ec4899 !important; background: rgba(236,72,153,0.08); width: 24px; height: 24px; border-radius: 6px; position: relative; }
            `;
            document.head.appendChild(style);
        }

        // Ensure fixed toast exists (once per page)
        if (!document.getElementById('seat-toast')) {
            const toast = document.createElement('div');
            toast.id = 'seat-toast';
            toast.innerHTML = '<span id="seat-toast-icon" style="font-size:18px;flex-shrink:0">🚫</span><span id="seat-toast-text"></span>';
            document.body.appendChild(toast);
        }

        // Update legend once
        const legend = document.querySelector('.seat-legend');
        if (legend && !legend.querySelector('.legend-pink')) {
            const pinkLegend = document.createElement('div');
            pinkLegend.className = 'legend-pink';
            pinkLegend.innerHTML = '<div class="seat pink-seat"></div> Ladies Seat';
            legend.appendChild(pinkLegend);
        }
        if (legend && !legend.querySelector('.legend-locked')) {
            const lockedLegend = document.createElement('div');
            lockedLegend.className = 'legend-locked';
            lockedLegend.innerHTML = '<div class="seat male-restricted"></div> Reserved (Women Near)';
            legend.appendChild(lockedLegend);
        }

        const user = state.user || (typeof api !== 'undefined' ? api.getCurrentUser() : null) || {};
        const isMale = String(user.gender || 'male').toLowerCase() !== 'female';

        seatGrid.innerHTML = ''
        getSeatRows().forEach((row) => {
            const orderedRow = row.slice().sort(seatSortValue)
            orderedRow.forEach((seat, index) => {
                if (orderedRow.length === 4 && index === 2) {
                    const aisle = document.createElement('div')
                    aisle.className = 'seat-aisle'
                    seatGrid.appendChild(aisle)
                }

                const button = document.createElement('button')
                const seatNumber = String(seat.seat_number)
                const isOccupied      = Boolean(seat.is_occupied)
                const isWomanOccupied = Boolean(seat.is_woman_occupied)
                const isMaleRestricted = Boolean(seat.male_restricted)
                const isLadiesOnly    = Boolean(
                    seat.is_pink_seat ||
                    seat.is_dynamic_women_only
                )
                const isSelected    = state.selectedSeats.has(seatNumber)
                const restrictionMsg = seat.restriction_reason || ''

                // Base classes
                button.type = 'button'
                button.className = 'seat'

                if (isOccupied) {
                    // Occupied seats
                    if (isWomanOccupied || isLadiesOnly) {
                        button.classList.add('woman-occupied', 'pink-seat')
                    } else {
                        button.classList.add('booked')
                    }
                    button.disabled = true
                    button.dataset.tooltip = (isWomanOccupied || isLadiesOnly) ? 'Occupied by female passenger' : 'Seat already booked'

                } else if (isMaleRestricted) {
                    // Available but locked for males — dynamic protection zone
                    button.classList.add('male-restricted', 'pink-seat')
                    button.dataset.tooltip = '🔒 Reserved – female passenger nearby'
                    if (isMale) {
                        button.disabled = false   // keep clickable so we can show why
                        button.addEventListener('click', () => {
                            showSeatToast(
                                restrictionMsg ||
                                `Seat ${seatNumber} is reserved because a female passenger is seated nearby. Male passengers cannot book this seat.`
                            )
                        })
                    } else {
                        // Female users can book these
                        if (isSelected) button.classList.add('selected')
                        button.addEventListener('click', () => {
                            if (state.selectedSeats.has(seatNumber)) {
                                state.selectedSeats.delete(seatNumber)
                            } else {
                                if (state.selectedSeats.size >= 6) { showAlert('Maximum 6 seats allowed.', 'warning'); return }
                                state.selectedSeats.add(seatNumber)
                            }
                            renderSeatMap(); updateSeatPricingUi(); syncBookingDraft()
                        })
                    }

                } else if (isLadiesOnly && !isOccupied) {
                    // Static ladies-only seat
                    button.classList.add('pink-seat', 'available')
                    if (isSelected) button.classList.add('selected')
                    button.dataset.tooltip = '👩 Women-priority seat'
                    button.addEventListener('click', () => {
                        if (isMale) {
                            showSeatToast(`Seat ${seatNumber} is a ladies-only seat reserved exclusively for female passengers.`)
                            return
                        }
                        if (state.selectedSeats.has(seatNumber)) {
                            state.selectedSeats.delete(seatNumber)
                        } else {
                            if (state.selectedSeats.size >= 6) { showAlert('Maximum 6 seats allowed.', 'warning'); return }
                            state.selectedSeats.add(seatNumber)
                        }
                        renderSeatMap(); updateSeatPricingUi(); syncBookingDraft()
                    })

                } else {
                    // Normal available seat
                    button.classList.add('available')
                    if (isSelected) button.classList.add('selected')
                    if (String(seat.seat_type || '').toLowerCase() === 'premium') button.classList.add('premium')
                    button.dataset.tooltip = 'Tap to select seat'
                    button.addEventListener('click', () => {
                        if (state.selectedSeats.has(seatNumber)) {
                            state.selectedSeats.delete(seatNumber)
                        } else {
                            if (state.selectedSeats.size >= 6) { showAlert('Maximum 6 seats allowed.', 'warning'); return }
                            state.selectedSeats.add(seatNumber)
                        }
                        renderSeatMap(); updateSeatPricingUi(); syncBookingDraft()
                    })
                }

                button.textContent = seat.seat_label || seatNumber
                seatGrid.appendChild(button)
            })
        })
    }

    function renderPassengerForms() {
        const container = $('passenger-forms-container')
        if (!container) return
        const selectedSeats = Array.from(state.selectedSeats).sort()
        if (!selectedSeats.length) {
            container.innerHTML = '<p style="color: var(--text-muted);">Select seats to continue.</p>'
            return
        }
        const draft = getStoredBookingDraft()
        const passengers = Array.isArray(draft.passengers) ? draft.passengers : []
        
        container.innerHTML = selectedSeats
            .map(
                (seat, index) => {
                    // Try to get data from the 'passengers' array or from top-level draft keys for first passenger
                    const pData = passengers.find(p => String(p.seat_number) === String(seat)) || {}
                    const defaultName = pData.name || (index === 0 ? draft.passenger_name : '') || ''
                    const defaultAge = pData.age || (index === 0 ? draft.passenger_age : '') || ''
                    const defaultGender = pData.gender || (index === 0 ? draft.passenger_gender : '') || getKnownProfileGender() || 'male'
                    
                    return `
                        <div class="passenger-entry" style="margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid var(--border-color);">
                            <label style="display: block; font-size: 12px; font-weight: 700; color: var(--primary-blue); margin-bottom: 8px;">SEAT ${escapeHtml(seat)}</label>
                            <div style="display:grid; grid-template-columns: 1fr 100px 120px; gap:12px;">
                                <input type="text" class="p-name-input" placeholder="Full Name"
                                    value="${escapeHtml(defaultName)}"
                                    style="width:100%; padding:12px 14px; border:1px solid var(--border-color); border-radius:8px;">
                                <input type="number" class="p-age-input" placeholder="Age"
                                    value="${escapeHtml(defaultAge)}"
                                    style="width:100%; padding:12px 14px; border:1px solid var(--border-color); border-radius:8px;">
                                <select class="p-gender-select" style="width:100%; padding:12px 14px; border:1px solid var(--border-color); border-radius:8px;">
                                    <option value="male" ${defaultGender === 'male' ? 'selected' : ''}>Male</option>
                                    <option value="female" ${defaultGender === 'female' ? 'selected' : ''}>Female</option>
                                    <option value="other" ${defaultGender === 'other' ? 'selected' : ''}>Other</option>
                                </select>
                            </div>
                        </div>
                    `
                }
            )
            .join('')
            
        // Attach event listeners for real-time syncing
        qsa('.p-name-input, .p-age-input, .p-gender-select', container).forEach(el => {
            el.addEventListener('input', () => syncBookingDraft())
            el.addEventListener('change', () => syncBookingDraft())
        })
    }

    function getSeatSelectionReturnUrl() {
        const scheduleId =
            state.schedule?.id ||
            new URLSearchParams(window.location.search).get('schedule_id') ||
            getRouteScheduleId() ||
            getStoredBookingDraft().schedule_id
        return scheduleId ? getBusDetailPath(scheduleId) : getPassengerRoute('seat-selection.html')
    }

    function refreshSeatBookingCta() {
        const isAuthenticated = Boolean(api?.isAuthenticated())
        const proceedButton = $('btn-proceed')
        const payButton = $('btn-pay')
        const passengerSection = $('passenger-details-section')
        const guestBanner = $('guest-booking-banner')

        if (proceedButton) {
            proceedButton.innerHTML = isAuthenticated
                ? 'Confirm Seats <i class="fas fa-check-circle"></i>'
                : 'Book Seat <i class="fas fa-arrow-right"></i>'
        }

        if (payButton) {
            payButton.innerHTML = isAuthenticated
                ? 'Proceed to Payment <i class="fas fa-arrow-right"></i>'
                : 'Login to Continue <i class="fas fa-arrow-right"></i>'
        }

        if (!isAuthenticated) {
            state.passengerDetailsVisible = false
            if (passengerSection) passengerSection.style.display = 'none'
            if (payButton) payButton.style.display = 'none'
        }

        if (guestBanner) {
            guestBanner.style.display = isAuthenticated ? 'none' : 'flex'
        }
    }

    function renderScheduleDetailsPanels() {
        if (!state.schedule) return

        const busImage = $('bus-image')
        if (busImage) {
            busImage.src = getBusImageForSchedule(state.schedule)
            busImage.alt = `${state.schedule.bus?.agency?.name || state.schedule.bus?.bus_number || 'Bus'} illustration`
        }

        const stopsHost = $('route-stop-list')
        const stops = Array.isArray(state.schedule.stops) ? state.schedule.stops : []
        if (stopsHost) {
            stopsHost.innerHTML = stops.length
                ? stops
                    .map((stop) => `
                        <div class="route-stop-item">
                            <div>
                                <strong>${escapeHtml(stop.name || 'Stop')}</strong>
                                <p>${escapeHtml(String(stop.status || 'scheduled').replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase()))}</p>
                            </div>
                            <div class="route-stop-time">${escapeHtml(stop.expected_reaching_time || '--')}</div>
                        </div>
                    `)
                    .join('')
                : `
                    <div class="route-stop-empty">
                        Route stop timings will appear once the operator publishes them.
                    </div>
                `
        }

        const pinkSeatCount = state.schedule.women_priority?.pink_seat_count || 0
        const pinkSeatNumbers = state.schedule.women_priority?.pink_seat_numbers || []
        const womenInfo = $('women-priority-box')
        if (womenInfo) {
            womenInfo.innerHTML = pinkSeatCount
                ? `
                    <strong>${pinkSeatCount} women-priority seats available</strong>
                    <p style="margin-top: 6px;">Pink seats: ${escapeHtml(pinkSeatNumbers.join(', '))}</p>
                `
                : `
                    <strong>Women priority enabled</strong>
                    <p style="margin-top: 6px;">This bus can reserve marked pink seats for women passengers when configured.</p>
                `
        }

        const saveRouteButton = $('save-route-button')
        const saveRouteStatus = $('save-route-status')
        const favoriteBusStatus = $('favorite-bus-status')
        const routeSource = state.schedule.bus?.route?.source || ''
        const routeDestination = state.schedule.bus?.route?.destination || ''
        const savedRoute = getSavedRouteRecord(routeSource, routeDestination)
        const favoriteBus = getFavoriteBusMeta(state.schedule)
        if (saveRouteButton) {
            saveRouteButton.textContent = savedRoute?.id ? 'Saved Route' : 'Save Route'
            saveRouteButton.disabled = !routeSource || !routeDestination
            saveRouteButton.onclick = async () => {
                await toggleSavedRoute(routeSource, routeDestination, state.schedule.bus?.route?.id || '', saveRouteButton)
                renderScheduleDetailsPanels()
            }
        }
        if (saveRouteStatus) {
            saveRouteStatus.textContent = savedRoute?.id
                ? 'This route is in your saved routes library.'
                : 'Save this route for one-click booking later.'
        }
        if (favoriteBusStatus) {
            if (!api?.isAuthenticated()) {
                favoriteBusStatus.textContent = 'Log in to build a favorite-bus history.'
            } else if (favoriteBus.is_favorite) {
                favoriteBusStatus.textContent = `Favorite bus tracked • viewed ${favoriteBus.view_count || 0} time${Number(favoriteBus.view_count || 0) === 1 ? '' : 's'}.`
            } else {
                favoriteBusStatus.textContent = 'Viewed buses will appear here once you open them.'
            }
        }

        const serviceList = $('service-tag-list')
        const amenities = Array.isArray(state.schedule.available_services) ? state.schedule.available_services : []
        const features = [
            ...amenities,
            formatBusType(state.schedule.bus?.bus_type),
            `Comfort Level ${state.schedule.bus?.comfort_level || 1}`,
        ].filter(Boolean)

        if (serviceList) {
            const uniqueFeatures = Array.from(new Set(features))
            serviceList.innerHTML = uniqueFeatures.length
                ? uniqueFeatures.map((feature) => `<span class="service-tag">${escapeHtml(feature)}</span>`).join('')
                : '<span class="service-tag">Standard service</span>'
        }

        const inventoryInfo = $('inventory-summary')
        if (inventoryInfo) {
            inventoryInfo.textContent = amenities.length
                ? `${amenities.length} onboard services available on this trip.`
                : 'Onboard services will appear here when published by the operator.'
        }

        refreshSeatBookingCta()
    }

    function updateSeatSummary() {
        if (!state.schedule) return
        const occupancy = Math.round(Number(state.schedule.occupancy_rate || 0))

        if ($('bus-name-display')) $('bus-name-display').textContent = state.schedule.bus?.agency?.name || state.schedule.bus?.bus_number || 'Bus details'
        if ($('bus-type')) $('bus-type').textContent = formatBusType(state.schedule.bus?.bus_type)
        if ($('route-source')) $('route-source').textContent = state.schedule.bus?.route?.source || 'Origin'
        if ($('route-dest')) $('route-dest').textContent = state.schedule.bus?.route?.destination || 'Destination'
        if ($('route-date')) $('route-date').textContent = formatDate(state.schedule.departure_time)
        if ($('route-time')) $('route-time').textContent = formatTime(state.schedule.departure_time)
        if ($('seat-availability')) $('seat-availability').textContent = String(state.schedule.available_seats ?? state.schedule.seats_remaining ?? 0)
        if ($('occupancy-rate')) $('occupancy-rate').textContent = `${occupancy}%`
        if ($('occupancy-bar')) $('occupancy-bar').style.width = `${Math.max(0, Math.min(100, occupancy))}%`
        if ($('demand-badge')) $('demand-badge').textContent = window.getDemandLevelBadge?.(state.schedule.pricing_preview?.demand_level || state.schedule.demand_level || 'Unknown') || 'Live Demand'
        if ($('gauge-label')) $('gauge-label').textContent = window.getDemandLevelBadge?.(state.schedule.pricing_preview?.demand_level || state.schedule.demand_level || 'Unknown') || 'Live Demand'
        if ($('gauge-subtext')) $('gauge-subtext').textContent = `${occupancy}% seats are currently occupied on this schedule.`
        if ($('ai-alert-message')) {
            const pinkSeatCount = state.schedule.women_priority?.pink_seat_count || 0
            const isFemalePassenger = String(state.user?.gender || '').toLowerCase() === 'female'
            $('ai-alert-message').textContent = pinkSeatCount
                ? isFemalePassenger
                    ? `${pinkSeatCount} pink seats are currently active on this bus from women bookings and nearby safety protection.`
                    : `${pinkSeatCount} pink seats are currently active for women passengers on this bus.`
                : 'This schedule is using live AI pricing based on real occupancy and demand.'
        }

        updateSeatPricingUi()
        renderSeatMap()
        renderScheduleDetailsPanels()
    }

    async function initSeatSelectionPage() {
        const urlParams = new URLSearchParams(window.location.search)
        const scheduleId = urlParams.get('schedule_id') || getRouteScheduleId() || getStoredBookingDraft().schedule_id
        if (!scheduleId) {
            showAlert('Please choose a bus schedule first.', 'warning')
            return
        }

        state.selectedSeats.clear()
        const storedDraft = getStoredBookingDraft()
        if (String(storedDraft.schedule_id || '') === String(scheduleId)) {
            ;(storedDraft.seat_numbers || []).forEach((seatNumber) => {
                if (seatNumber) state.selectedSeats.add(String(seatNumber))
            })
        }

        if (api?.isAuthenticated()) {
            try {
                state.user = await api.getProfile()
            } catch (error) {
                console.warn('Profile refresh unavailable for seat selection:', error)
            }
            try {
                state.loyalty = await api.getLoyaltyDetails()
            } catch (error) {
                console.warn('Loyalty details unavailable for seat selection:', error)
            }
            await loadSavedRoutesState()
        }

        state.schedule = normalizeWomenPriorityState(await api.getSchedule(scheduleId))
        state.latestPriceInfo = state.schedule?.pricing_preview || null
        syncBookingDraft()
        updateSeatSummary()

        const payButton = $('btn-pay')
        if (payButton) {
            payButton.addEventListener('click', () => {
                window.proceedToPayment()
            })
        }

        // Hydrate contact info
        const contactEmail = $('p-contact-email')
        const contactPhone = $('p-contact-phone')
        if (contactEmail) {
            contactEmail.value = storedDraft.passenger_email || state.user?.email || ''
            contactEmail.addEventListener('input', () => syncBookingDraft())
        }
        if (contactPhone) {
            contactPhone.value = storedDraft.passenger_phone || state.user?.phone || ''
            contactPhone.addEventListener('input', () => syncBookingDraft())
        }
    }

    function renderBookingsList(bookingsToRender = state.bookings) {
        const container = $('booking-list-container')
        if (!container) return

        if (!(bookingsToRender || []).length) {
            container.innerHTML = `
                ${renderEmptyState('fa-ticket-alt', 'No bookings found for this section', 'Search a new route or change your trip section to see more travel activity.')}
            `
            return
        }

        container.innerHTML = bookingsToRender
            .map((booking) => {
                const route = booking.schedule?.bus?.route || {}
                const departure = booking.schedule?.departure_time
                const seats = Array.isArray(booking.seat_numbers) ? booking.seat_numbers.join(', ') : booking.seat_numbers;
                const status = String(booking.booking_status || 'confirmed').toLowerCase()
                const busImage = getBusImageForSchedule(booking.schedule)
                const payment = booking.payment || {};
                const isPaid = payment.is_successful;
                
                return `
                    <article class="booking-card">
                        <div class="card-left">
                            <div style="display: flex; gap: 15px; align-items: flex-start;">
                                <img src="${busImage}" style="width: 100px; height: 75px; object-fit: cover; border-radius: 12px; flex-shrink: 0; box-shadow: 0 4px 8px rgba(0,0,0,0.1);" alt="Bus">
                                <div>
                                    <h3 style="font-size: 1.1rem; color: var(--primary);">${escapeHtml(route.source || '')} to ${escapeHtml(route.destination || '')}</h3>
                                    <div style="display: flex; gap: 8px; margin-top: 6px; flex-wrap: wrap;">
                                        <span class="badge ${getStatusBadgeClass(status)}" style="font-size: 0.75rem;">${escapeHtml(status.toUpperCase())}</span>
                                        <span class="badge ${isPaid ? 'badge-green' : 'badge-red'}" style="font-size: 0.75rem;">${isPaid ? 'PAID' : 'PENDING'}</span>
                                    </div>
                                    <p style="color: var(--text-muted); margin-top: 8px; font-size: 0.85rem;">Ref: ${escapeHtml(booking.booking_reference || 'N/A')}</p>
                                    ${payment.transaction_id ? `<p style="color: var(--text-muted); font-size: 0.8rem;">Txn: ${escapeHtml(payment.transaction_id)}</p>` : ''}
                                </div>
                            </div>
                        </div>
                        <div class="card-middle">
                            <p style="font-weight: 700; color: var(--primary);">${escapeHtml(booking.schedule?.bus?.agency?.name || 'Bus Service')}</p>
                            <p style="margin-top: 4px; font-size: 0.9rem;">${formatDate(departure)} • ${formatTime(departure)}</p>
                            <p style="margin-top: 8px; font-size: 0.9rem; font-weight: 600;">Seats: <span style="color: var(--accent);">${escapeHtml(seats || '-')}</span></p>
                        </div>
                        <div class="card-right">
                            <div style="text-align: right; margin-bottom: 12px;">
                                <p style="font-size: 0.8rem; color: var(--text-muted);">Total Amount</p>
                                <p style="font-size: 1.25rem; font-weight: 800; color: var(--success);">${formatCurrency(booking.final_price)}</p>
                            </div>
                            <div class="btn-group">
                                <button class="btn btn-outline" style="font-size: 0.85rem;" onclick="viewBookingDetails('${escapeHtml(booking.id)}')">Details</button>
                                ${status === 'confirmed' ? `<button class="btn btn-cancel" style="font-size: 0.85rem;" onclick="openCancelModal('${escapeHtml(booking.id)}')">Cancel</button>` : ''}
                            </div>
                        </div>
                    </article>
                `
            })
            .join('')
    }

    function renderBookingCharts() {
        if (!window.Chart) return

        const savingsCanvas = $('savingsChart')
        if (savingsCanvas) {
            new window.Chart(savingsCanvas, {
                type: 'bar',
                data: {
                    labels: state.bookings.slice(0, 6).map((booking) => booking.booking_reference || 'Booking'),
                    datasets: [{ label: 'Savings', data: state.bookings.slice(0, 6).map((booking) => Number(booking.discount_amount || 0)), backgroundColor: '#1A3E7A' }],
                },
                options: { plugins: { legend: { display: false } }, maintainAspectRatio: false },
            })
        }

        const demandCanvas = $('demandPieChart')
        if (demandCanvas) {
            const counts = {
                confirmed: state.bookings.filter((booking) => String(booking.booking_status).toLowerCase() === 'confirmed').length,
                completed: state.bookings.filter((booking) => String(booking.booking_status).toLowerCase() === 'completed').length,
                cancelled: state.bookings.filter((booking) => String(booking.booking_status).toLowerCase() === 'cancelled').length,
            }
            new window.Chart(demandCanvas, {
                type: 'doughnut',
                data: {
                    labels: ['Confirmed', 'Completed', 'Cancelled'],
                    datasets: [{ data: [counts.confirmed, counts.completed, counts.cancelled], backgroundColor: ['#1A3E7A', '#2ECC71', '#E74C3C'] }],
                },
                options: { maintainAspectRatio: false },
            })
        }
    }

    async function initBookingsPage() {
        const bookings = await api.getUserBookings()
        const upcomingResponse = await api.getUpcomingTrips()
        state.bookings = sortBookingsByDeparture(Array.isArray(bookings) ? bookings : [])

        const pageName = getPageName()
        const mode = getBookingPageMode(pageName)
        const upcomingTrips = Array.isArray(upcomingResponse?.upcoming_trips) ? upcomingResponse.upcoming_trips : []
        const completedCount = state.bookings.filter((booking) => String(booking.booking_status).toLowerCase() === 'completed').length
        const cancelledCount = state.bookings.filter((booking) => String(booking.booking_status).toLowerCase() === 'cancelled').length
        const now = Date.now()
        const displayBookings =
            mode === 'history'
                ? state.bookings.filter((booking) => {
                    const status = String(booking.booking_status || '').toLowerCase()
                    const departureTime = new Date(booking.schedule?.departure_time || 0).getTime()
                    return status === 'completed' || status === 'cancelled' || departureTime < now
                })
                : mode === 'upcoming' || mode === 'cancellation'
                    ? state.bookings.filter((booking) => {
                        const status = String(booking.booking_status || '').toLowerCase()
                        const departureTime = new Date(booking.schedule?.departure_time || 0).getTime()
                        return status === 'confirmed' && departureTime >= now
                    }).sort((left, right) => new Date(left.schedule?.departure_time || 0).getTime() - new Date(right.schedule?.departure_time || 0).getTime())
                    : state.bookings

        if ($('bookingPageTitle')) {
            $('bookingPageTitle').textContent =
                mode === 'history'
                    ? 'Booking History'
                    : mode === 'cancellation'
                        ? 'Cancellation Center'
                        : 'Upcoming Trips'
        }
        if ($('bookingPageSubtitle')) {
            $('bookingPageSubtitle').textContent =
                mode === 'history'
                    ? 'Review completed and cancelled trips, reopen your favorite routes, and compare how AI pricing performed over time.'
                    : mode === 'cancellation'
                        ? 'Check refundable trips, see AI-based refund guidance, and cancel within the allowed time window before departure.'
                        : 'Track all future journeys, departure windows, live route status, and AI-based travel alerts in one place.'
        }
        qsa('.booking-mode-pill').forEach((pill) => {
            const pillMode = pill.dataset.mode || ''
            const isActive =
                (mode === 'history' && pillMode === 'completed') ||
                ((mode === 'upcoming' || mode === 'cancellation') && pillMode === 'upcoming') ||
                (mode === 'all' && pillMode === 'all')
            pill.classList.toggle('active', isActive)
            pill.onclick = () => {
                if (pillMode === 'upcoming') {
                    window.location.href = getPassengerRoute('upcoming-trips.html')
                    return
                }
                if (pillMode === 'cancelled') {
                    window.location.href = getPassengerRoute('cancellation.html')
                    return
                }
                window.location.href = getPassengerRoute('booking-history.html')
            }
        })

        if ($('total-bookings-count')) $('total-bookings-count').textContent = String(state.bookings.length)
        if ($('upcoming-trips-count')) $('upcoming-trips-count').textContent = String(upcomingTrips.length)
        if ($('completed-trips-count')) $('completed-trips-count').textContent = String(completedCount)
        if ($('cancelled-trips-count')) $('cancelled-trips-count').textContent = String(cancelledCount)

        const totalSaved = state.bookings.reduce((sum, booking) => sum + Number(booking.discount_amount || 0), 0)
        if ($('total-saved-money')) $('total-saved-money').textContent = formatCurrency(totalSaved)

        const routeCounts = new Map()
        state.bookings.forEach((booking) => {
            const route = `${booking.schedule?.bus?.route?.source || ''} to ${booking.schedule?.bus?.route?.destination || ''}`.trim()
            if (!route || route === 'to') return
            routeCounts.set(route, (routeCounts.get(route) || 0) + 1)
        })
        const frequentRoute = Array.from(routeCounts.entries()).sort((left, right) => right[1] - left[1])[0]
        if ($('most-frequent-route')) $('most-frequent-route').textContent = frequentRoute?.[0] || 'No recent routes'
        if ($('frequent-route-count')) $('frequent-route-count').textContent = frequentRoute ? `${frequentRoute[1]} bookings` : '0 bookings'

        renderBookingsList(displayBookings)
        renderBookingCharts()
    }

    async function initSavedRoutesPage() {
        const [bookings, placePayload] = await Promise.all([
            api.getUserBookings(),
            api.getPlaceOptions('', 200),
        ])
        state.bookings = sortBookingsByDeparture(Array.isArray(bookings) ? bookings : [])
        const savedRoutes = await loadSavedRoutesState()
        const topRoute = savedRoutes[0]

        if ($('savedRoutesCount')) $('savedRoutesCount').textContent = String(savedRoutes.length)
        if ($('savedRoutesTopRoute')) $('savedRoutesTopRoute').textContent = topRoute ? `${topRoute.source} to ${topRoute.destination}` : 'No routes yet'
        if ($('savedRoutesTopRouteCount')) {
            $('savedRoutesTopRouteCount').textContent = topRoute ? `${topRoute.bookingCount} bookings` : 'Book your first route to save it'
        }

        const container = $('savedRoutesGrid')
        if (!container) return

        if (!savedRoutes.length) {
            container.innerHTML = renderEmptyState('fa-map-signs', 'No saved routes yet', 'Once you complete bookings, your frequent routes will appear here for one-click search.')
        } else {
            container.innerHTML = savedRoutes
                .map((route) => `
                    <article class="saved-route-card">
                        <div class="saved-route-meta">
                            <span class="route-pill"><i class="fas fa-map-pin"></i> ${route.isManual ? 'Manual save' : 'Favorite route'}</span>
                            <span class="collection-item-meta">${escapeHtml(String(route.bookingCount || 0))} bookings</span>
                        </div>
                        <h3>${escapeHtml(route.source)} to ${escapeHtml(route.destination)}</h3>
                        <p>Booked ${escapeHtml(String(route.seatsBooked || 0))} seats on this route. Use it to open live buses faster.</p>
                        <div class="collection-item-actions" style="margin-top: 18px;">
                            <span class="collection-item-meta">${route.lastTravelDate ? `Last trip ${formatDate(route.lastTravelDate)}` : 'Saved for quick access'}</span>
                            <div style="display:flex; gap:10px; flex-wrap:wrap;">
                                <a class="btn btn-outline" href="${buildSearchPageUrl(route.source, route.destination)}">Search Route</a>
                                ${route.id ? `<button class="btn btn-outline remove-saved-route-btn" data-saved-route-id="${escapeHtml(route.id)}">Remove</button>` : ''}
                            </div>
                        </div>
                    </article>
                `)
                .join('')
        }

        qsa('.remove-saved-route-btn', container).forEach((button) => {
            button.addEventListener('click', async () => {
                try {
                    await api.deleteSavedRoute(button.dataset.savedRouteId)
                    showAlert('Saved route removed.', 'success')
                    await initSavedRoutesPage()
                } catch (error) {
                    showAlert(error.message || 'Unable to remove saved route.', 'danger')
                }
            })
        })

        const places = Array.isArray(placePayload?.places) ? placePayload.places : []
        const options = places.map((place) => `<option value="${escapeHtml(place)}"></option>`).join('')
        if ($('savedRouteSourceList')) $('savedRouteSourceList').innerHTML = options
        if ($('savedRouteDestinationList')) $('savedRouteDestinationList').innerHTML = options

        const form = $('savedRouteForm')
        if (form && !form.dataset.bound) {
            form.dataset.bound = 'true'
            form.addEventListener('submit', async (event) => {
                event.preventDefault()
                const source = $('savedRouteSource')?.value?.trim()
                const destination = $('savedRouteDestination')?.value?.trim()
                if (!source || !destination) {
                    showAlert('Enter both From and To cities to save a route.', 'warning')
                    return
                }
                try {
                    await api.saveRoute({ source, destination })
                    showAlert('Route saved successfully.', 'success')
                    if ($('savedRouteSource')) $('savedRouteSource').value = ''
                    if ($('savedRouteDestination')) $('savedRouteDestination').value = ''
                    await initSavedRoutesPage()
                } catch (error) {
                    showAlert(error.message || 'Unable to save route.', 'danger')
                }
            })
        }
    }

    async function initFavoriteBusesPage() {
        const payload = await api.getFavoriteBuses()
        const favoriteBuses = Array.isArray(payload?.favorite_buses) ? payload.favorite_buses : []
        const topBus = payload?.top_favorite_bus || null

        if ($('favoriteBusesCount')) $('favoriteBusesCount').textContent = String(payload?.count ?? favoriteBuses.length)
        if ($('favoriteBusesTopName')) $('favoriteBusesTopName').textContent = topBus?.agency_name || topBus?.bus_number || 'No bus yet'
        if ($('favoriteBusesTopMeta')) {
            $('favoriteBusesTopMeta').textContent = topBus
                ? `${topBus.route?.source || topBus.source || ''} to ${topBus.route?.destination || topBus.destination || ''} • ${topBus.view_count || 0} views`
                : 'Open bus details pages to build your favorite-bus history'
        }

        const container = $('favoriteBusesGrid')
        if (!container) return

        if (!favoriteBuses.length) {
            container.innerHTML = renderEmptyState('fa-star', 'No favorite buses yet', 'Open bus details pages, and your most viewed buses will appear here automatically.')
            return
        }

        container.innerHTML = favoriteBuses
            .map((bus) => {
                const route = bus.route || {}
                const busImage = getBusImageForSchedule({
                    bus: {
                        bus_number: bus.bus_number,
                        agency: { name: bus.agency_name },
                    },
                })
                const amenities = (bus.amenities || []).slice(0, 3)
                const primaryAction = bus.current_schedule_id
                    ? `<a class="btn btn-primary" href="${getBusDetailPath(bus.current_schedule_id)}">View Bus</a>`
                    : `<a class="btn btn-outline" href="${buildSearchPageUrl(route.source || bus.source || '', route.destination || bus.destination || '')}">Search Route</a>`
                return `
                    <article class="recommendation-card">
                        <img src="${busImage}" alt="${escapeHtml(bus.bus_number || 'Bus')}" class="recommendation-image">
                        <div class="recommendation-meta">
                            <span class="status-pill info"><i class="fas fa-star"></i> Favorite bus</span>
                            <span class="collection-item-meta">${escapeHtml(String(bus.view_count || 0))} views</span>
                        </div>
                        <h3>${escapeHtml(bus.agency_name || bus.bus_number || 'Bus Service')}</h3>
                        <p>${escapeHtml(route.source || bus.source || '')} to ${escapeHtml(route.destination || bus.destination || '')}</p>
                        <div class="service-pill-row" style="margin-top: 14px;">
                            <span class="service-pill">${escapeHtml(bus.bus_number || '')}</span>
                            ${amenities.length ? amenities.map((amenity) => `<span class="service-pill">${escapeHtml(amenity)}</span>`).join('') : `<span class="service-pill">${escapeHtml(formatBusType(bus.bus_type || 'standard'))}</span>`}
                        </div>
                        <div class="collection-item-actions" style="margin-top: 18px;">
                            <span class="collection-item-meta">${bus.last_viewed_at ? `Last viewed ${escapeHtml(formatDate(bus.last_viewed_at))}` : 'Recently viewed'}</span>
                            ${primaryAction}
                        </div>
                    </article>
                `
            })
            .join('')
    }

    async function initLocationReminderPage() {
        const [notificationsResponse, upcomingResponse] = await Promise.all([
            api.getNotifications(),
            api.getUpcomingTrips(),
        ])
        state.notifications = getNotificationPayload(notificationsResponse)
        updateNotificationBadges(notificationsResponse?.unread_count || 0)

        const reminderNotifications = state.notifications.filter((notification) => {
            const type = String(notification.notification_type || '').toLowerCase()
            return type === 'location_reminder' || type === 'trip_update'
        })

        const tripsContainer = $('locationReminderTrips')
        const upcomingTrips = Array.isArray(upcomingResponse?.upcoming_trips) ? upcomingResponse.upcoming_trips : []
        if (tripsContainer) {
            tripsContainer.innerHTML = upcomingTrips.length
                ? upcomingTrips.slice(0, 4).map((trip) => `
                    <article class="collection-item">
                        <div class="collection-item-top">
                            <div class="collection-item-route">
                                <i class="fas fa-location-arrow"></i>
                                <span>${escapeHtml(trip.route?.source || '')} to ${escapeHtml(trip.route?.destination || '')}</span>
                            </div>
                            <span class="status-pill info">${escapeHtml(window.getDemandLevelBadge?.(trip.demand_level) || trip.demand_level || 'Upcoming')}</span>
                        </div>
                        <p class="collection-item-meta">${escapeHtml(trip.bus_number || '')} • ${escapeHtml(formatBusType(trip.bus_type || ''))}</p>
                        <div class="route-pill-row">
                            <span class="route-pill"><i class="fas fa-clock"></i> ${formatDate(trip.route?.departure_time)} • ${formatTime(trip.route?.departure_time)}</span>
                            <span class="route-pill"><i class="fas fa-couch"></i> ${escapeHtml(String(trip.available_seats ?? 0))} seats left</span>
                        </div>
                    </article>
                `).join('')
                : renderEmptyState('fa-route', 'No upcoming trips available for reminders', 'Once you have an upcoming trip, live stop reminders will show here.')
        }

        const notificationsContainer = $('locationReminderNotifications')
        if (!notificationsContainer) return
        notificationsContainer.innerHTML = reminderNotifications.length
            ? reminderNotifications.slice(0, 6).map((notification) => `
                <article class="reminder-card">
                    <div class="collection-item-top">
                        <h3>${escapeHtml(notification.title)}</h3>
                        <span class="status-pill ${notification.is_read ? 'info' : 'warning'}">${escapeHtml(String(notification.notification_type || '').replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase()))}</span>
                    </div>
                    <p>${escapeHtml(notification.message)}</p>
                    <div class="collection-item-actions">
                        <span class="collection-item-meta">${formatDate(notification.created_at)} • ${formatTime(notification.created_at)}</span>
                        ${notification.is_read ? '' : `<button class="btn btn-outline" onclick="markRead('${escapeHtml(notification.id)}')">Mark as read</button>`}
                    </div>
                </article>
            `).join('')
            : renderEmptyState('fa-map-pin', 'No location reminders yet', 'Operator stop updates and boarding reminders will appear here once your trip begins.')
    }

    async function initNotificationsPage() {
        const response = await api.getNotifications()
        state.notifications = getNotificationPayload(response)
        updateNotificationBadges(response?.unread_count || 0)
        const container = $('notificationsContainer')
        if (!container) return

        if (!state.notifications.length) {
            container.innerHTML = `
                <div class="notif-card">
                    <div class="notif-icon icon-system"><i class="fas fa-bell"></i></div>
                    <div class="notif-content">
                        <h4>No notifications yet</h4>
                        <p>We will show price alerts, booking updates, and reminders here.</p>
                        <span class="notif-time">Just now</span>
                    </div>
                    <div class="notif-actions"></div>
                </div>
            `
            return
        }

        container.innerHTML = state.notifications
            .map(
                (notification) => `
                    <div class="notif-card ${notification.is_read ? '' : 'unread'}">
                        <div class="notif-icon ${getNotificationIconClass(notification.notification_type)}"><i class="fas ${getNotificationIcon(notification.notification_type)}"></i></div>
                        <div class="notif-content">
                            <h4>${escapeHtml(notification.title)}</h4>
                            <p>${escapeHtml(notification.message)}</p>
                            <span class="notif-time">${formatDate(notification.created_at)} • ${formatTime(notification.created_at)}</span>
                        </div>
                        <div class="notif-actions">${notification.is_read ? '' : `<div class="action-btn" onclick="markRead('${escapeHtml(notification.id)}')">Mark as Read</div>`}</div>
                    </div>
                `
            )
            .join('')
    }

    async function initProfilePage() {
        const profile = state.user || (await api.getProfile())
        if ($('profile-first-name')) $('profile-first-name').value = profile.first_name || ''
        if ($('profile-last-name')) $('profile-last-name').value = profile.last_name || ''
        if ($('profile-email')) $('profile-email').value = profile.email || ''
        if ($('profile-phone')) $('profile-phone').value = profile.phone || ''
        if ($('profile-gender')) $('profile-gender').value = profile.gender || ''
        if ($('profile-dob')) $('profile-dob').value = profile.date_of_birth || ''
    }

    async function initLoyaltyPage() {
        state.loyalty = await api.getLoyaltyDetails()
        if ($('loyalty-balance')) $('loyalty-balance').textContent = String(state.loyalty.current_balance ?? 0)
        if ($('loyalty-membership')) $('loyalty-membership').textContent = `${getMembershipLabel()} • BUS COINS`
        if ($('loyalty-subtitle')) $('loyalty-subtitle').textContent = `Membership status: ${state.loyalty.membership?.plan_type || state.user?.membership_type || 'regular'}`

        if ($('loyaltyRewardsGrid')) {
            $('loyaltyRewardsGrid').innerHTML = `
                <div class="reward-card">
                    <div class="reward-icon"><i class="fas fa-coins"></i></div>
                    <h4>Current Balance</h4>
                    <div class="points-needed">${escapeHtml(String(state.loyalty.current_balance ?? 0))} Pts</div>
                    <button class="btn btn-outline" style="width: 100%;" disabled>Live Ledger</button>
                </div>
                <div class="reward-card">
                    <div class="reward-icon"><i class="fas fa-crown"></i></div>
                    <h4>Membership Plan</h4>
                    <div class="points-needed">${escapeHtml(getMembershipLabel())}</div>
                    <button class="btn btn-outline" style="width: 100%;" onclick="location.href='${getPassengerRoute('membership.html')}'">View Benefits</button>
                </div>
                <div class="reward-card">
                    <div class="reward-icon"><i class="fas fa-ticket-alt"></i></div>
                    <h4>Recent Trips</h4>
                    <div class="points-needed">${escapeHtml(String((state.loyalty.transactions || []).length))} entries</div>
                    <button class="btn btn-outline" style="width: 100%;" onclick="location.href='${getPassengerRoute('booking-history.html')}'">Open History</button>
                </div>
            `
        }

        const transactionsGrid = $('loyaltyTransactionsGrid')
        if (!transactionsGrid) return
        const transactions = state.loyalty.transactions || []
        transactionsGrid.innerHTML = transactions.length
            ? transactions.slice(0, 6).map((transaction) => `
                <div class="reward-card">
                    <div class="reward-icon"><i class="fas fa-history"></i></div>
                    <h4>${escapeHtml(String(transaction.transaction_type || '').replace(/\b\w/g, (char) => char.toUpperCase()))}</h4>
                    <div class="points-needed">${escapeHtml(String(transaction.points))} pts</div>
                    <p style="color: var(--text-muted); margin-top: 10px;">${escapeHtml(transaction.description || '')}</p>
                    <small style="display:block; margin-top:10px; color: var(--text-muted);">${formatDate(transaction.created_at)}</small>
                </div>
            `).join('')
            : `
                <div class="reward-card">
                    <div class="reward-icon"><i class="fas fa-receipt"></i></div>
                    <h4>No loyalty activity yet</h4>
                    <div class="points-needed">Book a trip to start earning</div>
                </div>
            `
    }

    async function initPaymentPage() {
        const urlParams = new URLSearchParams(window.location.search)
        const paymentContext = (urlParams.get('context') || '').toLowerCase()
        const button = $('btn-submit-payment')
        if (!button) return

        try {
            state.loyalty = state.loyalty || (await api.getLoyaltyDetails())
        } catch (error) {
            console.warn('Loyalty details unavailable on payment page:', error)
        }

        const setText = (id, value) => {
            if ($(id)) $(id).textContent = value
        }

        if ($('payment-loyalty-value')) $('payment-loyalty-value').textContent = String(state.loyalty?.current_balance ?? state.user?.loyalty_points ?? 0)
        if ($('payment-membership-value')) $('payment-membership-value').textContent = getMembershipLabel()

        if (paymentContext === 'membership') {
            state.membership = state.membership || await api.getMembershipDetails()
            const membershipDraft = getStoredMembershipDraft()
            const selectedPlanId = String(urlParams.get('plan') || membershipDraft.plan || '').toLowerCase()
            const selectedPlan = (state.membership?.plans || []).find((plan) => String(plan.id).toLowerCase() === selectedPlanId)

            if (!selectedPlan) {
                showAlert('Membership selection is missing. Please choose a plan again.', 'warning')
                return
            }

            setStoredMembershipDraft({
                ...membershipDraft,
                plan: selectedPlan.id,
                title: selectedPlan.title,
                monthly_price: Number(selectedPlan.monthly_price || 0),
                description: selectedPlan.description || '',
                benefits: selectedPlan.benefits || [],
            })

            setText('payment-page-title', 'Complete Membership Payment')
            setText('payment-section-title', 'Membership Summary')
            setText('payment-route-summary', `${selectedPlan.title} Membership • Monthly plan activation`)
            setText('payment-selected-label', 'Selected Plan:')
            setText('payment-selected-seats', selectedPlan.title)
            setText('payment-account-section-title', 'Account Summary')
            setText('payment-membership-copy', 'Current plan')
            setText('payment-loyalty-copy', 'Current loyalty points')

            if ($('payment-name-group')) $('payment-name-group').style.display = 'none'
            if ($('payment-age-group')) $('payment-age-group').style.display = 'none'
            if ($('payment-phone-group')) $('payment-phone-group').style.display = 'none'

            if ($('ai-saving-text')) {
                $('ai-saving-text').textContent = selectedPlan.description || 'Payment is required before this membership becomes active.'
            }

            const total = Number(selectedPlan.monthly_price || 0)
            button.textContent = `Pay ${formatCurrency(total)} and Activate ${selectedPlan.title}`
            button.addEventListener('click', async () => {
                const paymentMethod = $('payment-method')?.value || 'upi'
                button.disabled = true
                button.textContent = 'Processing Payment...'

                try {
                    const result = await api.upgradeMembership(
                        selectedPlan.id,
                        paymentMethod,
                        { source: 'membership_payment_page', context: 'membership_upgrade' },
                    )
                    state.membership = result
                    state.user = api.updateStoredUser({ membership_type: result.membership_type })
                    clearStoredMembershipDraft()
                    showAlert(result.message || 'Membership activated successfully.', 'success')
                    window.location.href = `${getPassengerRoute('membership.html')}?activated=${encodeURIComponent(selectedPlan.id)}`
                } catch (error) {
                    showAlert(error.message || 'Membership payment could not be completed.', 'danger')
                    button.disabled = false
                    button.textContent = `Pay ${formatCurrency(total)} and Activate ${selectedPlan.title}`
                }
            })
            return
        }

        const draft = getStoredBookingDraft()
        if (!draft.schedule_id || !(draft.seat_numbers || []).length) {
            showAlert('Your seat selection is missing. Please choose seats again.', 'warning')
            return
        }

        const schedule = state.schedule && String(state.schedule.id) === String(draft.schedule_id)
            ? state.schedule
            : await api.getSchedule(draft.schedule_id)

        if ($('payment-route-summary')) {
            $('payment-route-summary').textContent = `${schedule.bus?.route?.source || ''} to ${schedule.bus?.route?.destination || ''} • ${formatDate(schedule.departure_time)} • ${formatTime(schedule.departure_time)}`
        }
        if ($('payment-selected-seats')) $('payment-selected-seats').textContent = (draft.seat_numbers || []).join(', ')
        if ($('ai-saving-text')) {
            const savings = Number(schedule.pricing_preview?.price_breakdown?.total_discount || 0) * Number(draft.seat_numbers.length || 1)
            $('ai-saving-text').textContent = savings > 0 ? `${formatCurrency(savings)} below the adjusted demand price.` : 'Live AI pricing has been applied to this trip.'
        }
        if ($('passenger-name')) $('passenger-name').value = draft.passenger_name || getFullName()
        if ($('passenger-phone')) $('passenger-phone').value = draft.passenger_phone || state.user?.phone || ''
        if ($('passenger-age') && draft.passenger_age) $('passenger-age').value = draft.passenger_age
        if ($('passenger-gender')) {
            const preferredGender = draft.passenger_gender || getKnownProfileGender() || 'male'
            $('passenger-gender').value = String(preferredGender).toLowerCase()
        }

        const total = Number(draft.total_price || 0)
        button.textContent = total ? `Confirm Booking • ${formatCurrency(total)}` : 'Confirm Booking'
        button.addEventListener('click', async () => {
            const passengerName = $('passenger-name')?.value?.trim()
            const passengerPhone = $('passenger-phone')?.value?.trim()
            const passengerAge = $('passenger-age')?.value?.trim()
            const passengerGender = $('passenger-gender')?.value || getKnownProfileGender() || 'male'
            const paymentMethod = $('payment-method')?.value || 'upi'

            if (!passengerName) {
                showAlert('Please enter the passenger name.', 'warning')
                return
            }
            if (!passengerPhone || !window.validatePhone?.(passengerPhone)) {
                showAlert('Please enter a valid 10-digit phone number.', 'warning')
                return
            }

            button.disabled = true
            button.textContent = 'Confirming...'

            try {
                const result = await api.createBooking({
                    schedule_id: draft.schedule_id,
                    passenger_name: passengerName,
                    passenger_email: draft.passenger_email || state.user?.email,
                    passenger_phone: passengerPhone,
                    passenger_gender: passengerGender,
                    seat_numbers: draft.seat_numbers,
                    payment_method: paymentMethod,
                })
                setStoredBookingResult(result)
                window.location.href = `${getPassengerRoute('booking-success.html')}?booking_id=${encodeURIComponent(result.booking.id)}`
            } catch (error) {
                showAlert(error.message || 'Booking could not be completed.', 'danger')
                button.disabled = false
                button.textContent = total ? `Confirm Booking • ${formatCurrency(total)}` : 'Confirm Booking'
            }
        })
    }

    async function initBookingSuccessPage() {
        const result = getStoredBookingResult()
        const booking = result.booking
        const summaryHost = $('bookingSuccessContainer')
        if (!summaryHost) return

        if (!booking) {
            summaryHost.innerHTML = `
                <div class="passenger-form">
                    <h2>Booking confirmation unavailable</h2>
                    <p style="margin-top: 12px; color: var(--text-muted);">The latest booking confirmation was not found in this session.</p>
                    <button class="btn btn-primary" style="margin-top: 24px;" onclick="location.href='${getPassengerRoute('booking-history.html')}'">Open Booking History</button>
                </div>
            `
            return
        }

        const busImage = getBusImageForSchedule(booking.schedule)
        summaryHost.innerHTML = `
            <div class="passenger-form">
                <div style="display: flex; justify-content: center; margin-bottom: 24px;">
                    <img src="${busImage}" style="width: 100%; max-width: 400px; height: 200px; object-fit: cover; border-radius: 12px; box-shadow: 0 8px 16px rgba(0,0,0,0.1);" alt="Bus">
                </div>
                <h2 style="margin-bottom: 12px;">Booking Confirmed</h2>
                <p style="color: var(--text-muted);">Your trip is confirmed and now visible in your booking history.</p>
                <div style="display:grid; gap:12px; margin-top:24px;">
                    <div><strong>Reference:</strong> ${escapeHtml(booking.booking_reference || '')}</div>
                    <div><strong>Passenger:</strong> ${escapeHtml(booking.passenger_name || '')}</div>
                    <div><strong>Route:</strong> ${escapeHtml(booking.schedule?.bus?.route?.source || '')} to ${escapeHtml(booking.schedule?.bus?.route?.destination || '')}</div>
                    <div><strong>Departure:</strong> ${formatDate(booking.schedule?.departure_time)} • ${formatTime(booking.schedule?.departure_time)}</div>
                    <div><strong>Seats:</strong> ${escapeHtml((booking.seat_numbers || []).join(', '))}</div>
                    <div><strong>Final Fare:</strong> ${formatCurrency(booking.final_price)}</div>
                </div>
                <div style="display:flex; gap:12px; margin-top:28px; flex-wrap:wrap;">
                    <button class="btn btn-primary" onclick="location.href='${getPassengerRoute('booking-history.html')}'">Open Booking History</button>
                    <button class="btn btn-outline" onclick="location.href='${getPassengerRoute('search.html')}'">Book Another Trip</button>
                </div>
            </div>
        `
    }

    window.performBusSearch = function () {
        $('searchButton')?.click()
    }

    window.toggleOption = function (type) {
        if (type === 'premium' && String(state.user?.membership_type || '').toLowerCase() === 'regular') {
            showAlert('Upgrade membership to unlock fare discounts.', 'info')
            window.location.href = getPassengerRoute('membership.html')
            return
        }
        const toggle = $(`${type}-toggle`)
        if (toggle) toggle.classList.toggle('active')
    }

    window.togglePassengerDetails = function () {
        if (!state.selectedSeats.size) {
            showAlert('Select at least one seat to continue.', 'warning')
            return
        }
        if (!api?.isAuthenticated()) {
            syncBookingDraft()
            window.location.href = buildLoginRedirectUrl(getSeatSelectionReturnUrl())
            return
        }
        state.passengerDetailsVisible = !state.passengerDetailsVisible
        if ($('passenger-details-section')) $('passenger-details-section').style.display = state.passengerDetailsVisible ? 'block' : 'none'
        if ($('btn-pay')) $('btn-pay').style.display = state.passengerDetailsVisible ? 'inline-flex' : 'none'
        renderPassengerForms()
        syncBookingDraft()
    }

    window.proceedToPayment = function () {
        if (!state.selectedSeats.size) {
            showAlert('Select at least one seat before continuing.', 'warning')
            return
        }
        syncBookingDraft()
        if (!api?.isAuthenticated()) {
            window.location.href = buildLoginRedirectUrl(getSeatSelectionReturnUrl())
            return
        }
        window.location.href = getPassengerRoute('payment.html')
    }

    window.viewBookingDetails = function (bookingId) {
        const booking = state.bookings.find((item) => String(item.id) === String(bookingId))
        if (!booking) return
        if ($('modal-passenger-name')) $('modal-passenger-name').textContent = booking.passenger_name || '-'
        if ($('modal-base-fare')) $('modal-base-fare').textContent = formatCurrency(booking.base_fare)
        if ($('modal-ai-adjustment')) {
            const adjustment = Number(booking.dynamic_price || 0) - Number(booking.base_fare || 0)
            $('modal-ai-adjustment').textContent = `${adjustment >= 0 ? '+' : '-'} ${formatCurrency(Math.abs(adjustment))}`
        }
        if ($('modal-loyalty-discount')) $('modal-loyalty-discount').textContent = formatCurrency(booking.discount_amount || 0)
        if ($('modal-final-price')) $('modal-final-price').textContent = formatCurrency(booking.final_price)
        window.showModal?.('detailsModal')
    }

    window.openCancelModal = function (bookingId) {
        const booking = state.bookings.find((item) => String(item.id) === String(bookingId))
        if (!booking) return
        state.activeBooking = booking
        const departure = new Date(booking.schedule?.departure_time)
        const hoursUntilDeparture = Math.max(0, (departure.getTime() - Date.now()) / (1000 * 60 * 60))
        const refundPercent = hoursUntilDeparture >= 24 ? 100 : 80
        const refundAmount = (Number(booking.final_price || 0) * refundPercent) / 100
        const cancellationFee = Number(booking.final_price || 0) - refundAmount
        if ($('cancel-ai-alert')) $('cancel-ai-alert').textContent = refundPercent === 100 ? 'Full refund available because departure is more than 24 hours away.' : 'An 80% refund applies (20% reduction) as departure is within 24 hours.'
        if ($('cancel-amount-paid')) $('cancel-amount-paid').textContent = formatCurrency(booking.final_price)
        if ($('cancel-fee')) $('cancel-fee').textContent = formatCurrency(cancellationFee)
        if ($('cancel-refund-amount')) $('cancel-refund-amount').textContent = formatCurrency(refundAmount)
        window.showModal?.('cancelModal')
    }

    window.confirmCancelBooking = async function () {
        if (!state.activeBooking) return
        const cancelButton = $('cancelConfirmBtn')
        if (cancelButton) {
            cancelButton.disabled = true
            cancelButton.textContent = 'Cancelling...'
        }
        try {
            const response = await api.cancelBooking(state.activeBooking.id, $('cancelReason')?.value || '')
            showAlert(
                response?.cancellation_reference
                    ? `Booking cancelled successfully. Cancellation No: ${response.cancellation_reference}`
                    : 'Booking cancelled successfully.',
                'success'
            )
            window.hideModal?.('cancelModal')
            await initBookingsPage()
        } catch (error) {
            showAlert(error.message || 'Unable to cancel this booking.', 'danger')
        } finally {
            if (cancelButton) {
                cancelButton.disabled = false
                cancelButton.textContent = 'Confirm Cancel'
            }
        }
    }

    window.markRead = async function (notificationId) {
        try {
            await api.markNotificationRead(notificationId)
            await initNotificationsPage()
        } catch (error) {
            showAlert(error.message || 'Unable to update notification.', 'danger')
        }
    }

    window.saveProfile = async function () {
        const payload = {
            first_name: $('profile-first-name')?.value?.trim() || '',
            last_name: $('profile-last-name')?.value?.trim() || '',
            phone: $('profile-phone')?.value?.trim() || '',
            gender: $('profile-gender')?.value || '',
            date_of_birth: $('profile-dob')?.value || null,
        }

        if (payload.phone && !window.validatePhone?.(payload.phone)) {
            showAlert('Enter a valid 10-digit phone number.', 'warning')
            return
        }

        try {
            state.user = await api.updateProfile(payload)
            updateUserShell()
            showAlert('Profile updated successfully.', 'success')
        } catch (error) {
            showAlert(error.message || 'Profile update failed.', 'danger')
        }
    }

    window.openModal = window.showModal
    window.closeModal = window.hideModal

    document.addEventListener('DOMContentLoaded', async () => {
        const pageName = getPageName()
        if (!ensureAuthenticated(pageName)) return

        renderSearchTopActions()
        await bootstrapSession()

        try {
            if (pageName === 'dashboard.html') await initDashboardPage()
            if (pageName === 'search.html') await initSearchPage()
            if (pageName === 'seat-selection.html') await initSeatSelectionPage()
            if (pageName === 'my-bookings.html' || pageName === 'upcoming-trips.html' || pageName === 'cancellation.html' || pageName === 'booking-history.html') await initBookingsPage()
            if (pageName === 'notifications.html') await initNotificationsPage()
            if (pageName === 'profile.html') await initProfilePage()
            if (pageName === 'loyalty.html') await initLoyaltyPage()
        if (pageName === 'saved-routes.html') await initSavedRoutesPage()
        if (pageName === 'favorite-buses.html') await initFavoriteBusesPage()
        if (pageName === 'location-reminder.html') await initLocationReminderPage()
            if (pageName === 'payment.html') await initPaymentPage()
            if (pageName === 'booking-success.html') await initBookingSuccessPage()
        } catch (error) {
            console.error(`Failed to initialize ${pageName}:`, error)
            showAlert(error.message || 'Unable to load page data right now.', 'danger')
        }
    })
})()
