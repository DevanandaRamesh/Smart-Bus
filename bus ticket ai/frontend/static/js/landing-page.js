;(function () {
    function $(id) {
        return document.getElementById(id)
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;')
    }

    function sanitizeSvgText(value, fallback = '') {
        return String(value || fallback || '')
            .replace(/[&<>"']/g, '')
            .slice(0, 42)
    }

    function buildBusImage(title, subtitle) {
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

    function buildSearchUrl(source, destination, journeyDate) {
        const params = new URLSearchParams()
        if (source) params.set('source', source)
        if (destination) params.set('destination', destination)
        if (journeyDate) params.set('journey_date', journeyDate)
        return `search.html?${params.toString()}`
    }


    function clearStoredSession() {
        if (window.api && typeof window.api.clearSession === 'function') {
            window.api.clearSession()
        }
        if (window.authHelper && typeof window.authHelper.clearTokens === 'function') {
            window.authHelper.clearTokens()
        }
        localStorage.removeItem('accessToken')
        localStorage.removeItem('refreshToken')
        localStorage.removeItem('user')
    }

    async function renderLandingAuthActions() {
        const host = $('landingAuthActions')
        if (!host || !window.api) return

        const renderGuestActions = () => {
            host.innerHTML = '<a href="/login.html" id="landing-login-link" class="btn btn-outline" style="padding: 8px 16px;">Login / Register</a>'
            const loginLink = host.querySelector('#landing-login-link')
            if (loginLink) {
                loginLink.addEventListener('click', () => {
                    clearStoredSession()
                })
            }
        }

        renderGuestActions()

        if (!window.api.isAuthenticated()) {
            return
        }

        let currentUser = window.api.getCurrentUser() || {}
        try {
            currentUser = await window.api.getProfile()
        } catch (error) {
            window.api.clearSession()
            renderGuestActions()
            return
        }

        if (!currentUser || !currentUser.id) {
            window.api.clearSession()
            renderGuestActions()
            return
        }

        host.innerHTML = `
            <a href="/dashboard/" class="btn btn-outline" style="padding: 8px 16px; margin-right: 8px;">My Dashboard</a>
            <a href="/login.html" class="btn btn-primary" style="padding: 8px 16px;" onclick="event.preventDefault(); window.api.clearSession(); window.location.href='/login.html'">Logout</a>
        `
    }

    function uniqueRouteOptions(routes) {
        const places = new Set()
        ;(routes || []).forEach((route) => {
            if (typeof route === 'string') {
                if (route) places.add(route)
                return
            }
            if (route?.source) places.add(route.source)
            if (route?.destination) places.add(route.destination)
        })
        return Array.from(places).sort((left, right) => left.localeCompare(right))
    }

    function renderLandingRouteOptions(routes) {
        const datalist = $('landing-route-options')
        if (!datalist) return

        const places = uniqueRouteOptions(routes)
        datalist.innerHTML = places
            .map((place) => `<option value="${escapeHtml(place)}"></option>`)
            .join('')
    }

    function wireLandingSearchForm() {
        const sourceInput = $('landing-source')
        const destinationInput = $('landing-destination')
        const journeyDateInput = $('landing-journey-date')
        const swapButton = document.querySelector('.swap-btn')

        if (journeyDateInput) {
            const today = new Date().toISOString().split('T')[0]
            journeyDateInput.min = today
            if (!journeyDateInput.value) {
                journeyDateInput.value = today
            }
        }

        if (swapButton && sourceInput && destinationInput) {
            swapButton.addEventListener('click', (event) => {
                event.preventDefault()
                const currentSource = sourceInput.value
                sourceInput.value = destinationInput.value
                destinationInput.value = currentSource
            })
        }
    }

    function renderFeaturedBuses(items) {
        const host = $('landing-featured-routes')
        const status = $('landing-route-status')
        if (!host) return

        if (!Array.isArray(items) || !items.length) {
            if (status) status.textContent = 'No upcoming buses are published yet for route discovery.'
            host.innerHTML = ''
            return
        }

        if (status) {
            status.textContent = 'Explore our premium fleet and live routes available for booking.'
        }

        host.innerHTML = items
            .map((item) => {
                const route = item.bus?.route || {}
                const title = item.bus?.agency?.name || item.bus?.bus_number || 'SmartBus Route'
                const subTitle = `${route.source || 'Origin'} → ${route.destination || 'Destination'}`
                const busImage = buildBusImage(title, subTitle)
                const highlights = Array.isArray(item.feature_highlights) ? item.feature_highlights.slice(0, 3) : []
                const travelDate = item.travel_date || item.departure_time?.split('T')?.[0] || ''
                const routeUrl = buildSearchUrl(route.source, route.destination, travelDate)

                return `
                    <a class="route-bus-card" href="${routeUrl}">
                        <div style="position:relative; overflow:hidden;">
                            <img class="route-bus-image" src="${busImage}" alt="${escapeHtml(title)}">
                            <div style="position:absolute; top:15px; right:15px; background:rgba(10,31,68,0.8); color:white; padding:4px 12px; border-radius:20px; font-size:0.75rem; font-weight:700; backdrop-filter:blur(5px);">
                                <i class="fas fa-bolt" style="color:#F1C40F; margin-right:5px;"></i> AI Price
                            </div>
                        </div>
                        <div class="route-bus-body">
                            <div class="route-bus-meta">
                                <span><i class="far fa-clock"></i> ${escapeHtml(window.formatTime?.(item.departure_time) || '--')}</span>
                                <span style="color:${(item.available_seats < 10) ? 'var(--primary)' : 'inherit'}">
                                    <i class="fas fa-chair"></i> ${escapeHtml(String(item.available_seats ?? 0))} seats
                                </span>
                            </div>
                            <div class="route-bus-title">${escapeHtml(title)}</div>
                            <div class="route-bus-line"><i class="fas fa-map-marker-alt" style="font-size:0.8rem; opacity:0.6;"></i> ${escapeHtml(subTitle)}</div>
                            <div class="route-chip-list">
                                ${highlights.length
                                    ? highlights.map((highlight) => `<span class="route-chip">${escapeHtml(highlight)}</span>`).join('')
                                    : '<span class="route-chip">Luxury Sleeper</span><span class="route-chip">AC</span>'}
                            </div>
                            <div class="route-bus-footer">
                                <strong>${window.formatCurrency?.(item.current_price || item.base_price) || item.current_price || item.base_price}</strong>
                                <span class="route-bus-link">Book Now <i class="fas fa-chevron-right" style="font-size:0.7rem; margin-left:4px;"></i></span>
                            </div>
                        </div>
                    </a>
                `
            })
            .join('')
        
        // Re-observe new elements for reveal animations if the observer exists
        if (window.observer) {
            document.querySelectorAll('.route-bus-card').forEach(el => {
                if (el.style.opacity === '') {
                    el.style.opacity = '0';
                    el.style.transform = 'translateY(30px)';
                    el.style.transition = 'all 0.6s cubic-bezier(0.4, 0, 0.2, 1)';
                    window.observer.observe(el);
                }
            });
        }
    }

    function renderLiveDemand(items) {
        const host = $('landing-demand-feed')
        if (!host) return

        if (!Array.isArray(items) || !items.length) {
            host.innerHTML = `
                <div class="feed-item medium">
                    <div class="route-name">Preparing Live Feed <i class="fas fa-sync fa-spin"></i></div>
                    <div class="occupancy-container">
                        <div class="occupancy-bar">
                            <div class="occupancy-fill" style="width: 45%;"></div>
                        </div>
                    </div>
                    <div class="demand-label">
                        <span>Scanning Routes</span>
                        <span>45%</span>
                    </div>
                </div>
            `
            return
        }

        host.innerHTML = items
            .map((item) => {
                const occupancy = Math.max(0, Math.min(100, Math.round(Number(item.occupancy_rate || 0))))
                let demandClass = 'medium'
                let demandIcon = 'fa-clock'
                let demandText = item.demand_level || 'Normal'
                
                if (occupancy >= 75) {
                    demandClass = 'high'
                    demandIcon = 'fa-bolt'
                    demandText = 'High Demand'
                } else if (occupancy <= 40) {
                    demandClass = 'low'
                    demandIcon = 'fa-check-circle'
                    demandText = 'Great Value'
                }

                return `
                    <div class="feed-item ${demandClass}">
                        <div class="route-name">${escapeHtml(item.route_name || 'Live route')} <i class="fas ${demandIcon}"></i></div>
                        <div class="occupancy-container">
                            <div class="occupancy-bar">
                                <div class="occupancy-fill" style="width:${occupancy}%;"></div>
                            </div>
                        </div>
                        <div class="demand-label">
                            <span>${escapeHtml(demandText)}</span>
                            <span>${occupancy}% Full</span>
                        </div>
                    </div>
                `
            })
            .join('')
        
        if (window.observer) {
            document.querySelectorAll('.feed-item').forEach(el => {
                if (el.style.opacity === '') {
                    el.style.opacity = '0';
                    el.style.transform = 'translateY(30px)';
                    el.style.transition = 'all 0.6s cubic-bezier(0.4, 0, 0.2, 1)';
                    window.observer.observe(el);
                }
            });
        }
    }

    function updateBestDeal(bestDeal) {
        const badge = document.querySelector('.ai-price-ticker .badge')
        if (!badge) return

        if (!bestDeal) {
            badge.textContent = 'No live deals available yet'
            return
        }

        badge.textContent = `${bestDeal.route_name || 'Best Route'} @ ${window.formatCurrency?.(bestDeal.current_price) || bestDeal.current_price}`
    }

    async function initLandingPage() {
        wireLandingSearchForm()
        await renderLandingAuthActions()

        if (!window.api) return

        try {
            let places = []
            try {
                const placePayload = await window.api.getPlaceOptions()
                places = Array.isArray(placePayload?.places) ? placePayload.places : []
            } catch (placeError) {
                places = []
            }

            if (!places.length) {
                const routePayload = await window.api.getRoutes()
                places = routePayload?.routes || []
            }

            renderLandingRouteOptions(places)

            const response = await window.api.getFeaturedSchedules(6)
            renderFeaturedBuses(response?.featured_buses || [])
            renderLiveDemand(response?.live_demand || [])
            updateBestDeal(response?.best_deal || null)
        } catch (error) {
            const status = $('landing-route-status')
            if (status) {
                status.textContent = error.message || 'Unable to load live route schedules right now.'
            }
            renderFeaturedBuses([])
            renderLiveDemand([])
            updateBestDeal(null)
        }
    }

    document.addEventListener('DOMContentLoaded', initLandingPage)
})()
