document.addEventListener('DOMContentLoaded', () => {
    loadBookings();
});

async function loadBookings(filter = 'upcoming') {
    const container = document.getElementById('bookingsContainer');
    const emptyState = document.getElementById('emptyBookings');

    // Show loading
    container.innerHTML = `
        <div class="text-center py-5">
            <div class="spinner-border text-primary" role="status"></div>
            <p class="mt-3 text-muted">Fetching your trips...</p>
        </div>
    `;

    try {
        const bookings = await api.getUserBookings();

        if (!bookings || bookings.length === 0) {
            container.classList.add('d-none');
            emptyState.classList.remove('d-none');
            return;
        }

        // Sort and filter
        const filtered = bookings.filter(b => {
            const tripDate = new Date(b.schedule_departure_time);
            const now = new Date();
            if (filter === 'upcoming') return tripDate >= now;
            return tripDate < now;
        });

        if (filtered.length === 0) {
            container.innerHTML = `<div class="text-center py-5 text-muted">No ${filter} bookings found</div>`;
            return;
        }

        container.classList.remove('d-none');
        emptyState.classList.add('d-none');

        container.innerHTML = filtered.map(booking => {
            const date = new Date(booking.schedule.departure_time);
            const statusClass = booking.booking_status.toLowerCase() === 'confirmed' ? 'success' : 'warning';
            const payment = booking.payment || {};
            
            return `
            <div class="booking-card shadow-sm border-0 mb-3 anim-fade-in card">
                <div class="card-body p-4">
                    <div class="row align-items-center">
                        <div class="col-md-2 text-center text-md-start mb-3 mb-md-0">
                            <div class="h4 fw-bold mb-0">${date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }).replace(/\b(am|pm|AM|PM)\s+(am|pm|AM|PM)\b/i, '$1')}</div>
                            <div class="small text-muted">${date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })}</div>
                        </div>
                        <div class="col-md-4 mb-3 mb-md-0">
                            <div class="d-flex align-items-center">
                                <div class="fw-bold fs-5">${booking.schedule.bus.route.source}</div>
                                <i class="fas fa-arrow-right mx-3 text-muted small"></i>
                                <div class="fw-bold fs-5">${booking.schedule.bus.route.destination}</div>
                            </div>
                            <div class="small text-muted mt-1">
                                <span class="fw-bold text-primary">${booking.schedule.bus.agency.name}</span> | 
                                Seat: <span class="badge bg-light text-dark border">${Array.isArray(booking.seat_numbers) ? booking.seat_numbers.join(', ') : booking.seat_numbers}</span>
                            </div>
                        </div>
                        <div class="col-md-3 mb-3 mb-md-0">
                            <div class="small text-muted mb-1">
                                Payment: <span class="text-dark fw-bold">${payment.is_successful ? 'Paid' : (booking.payment_status || 'Pending')}</span>
                            </div>
                            <div class="small text-truncate text-muted" title="${payment.transaction_id || 'N/A'}">
                                Ref: ${payment.transaction_id || booking.booking_reference || 'N/A'}
                            </div>
                            <div class="fw-bold text-success">₹${booking.final_price}</div>
                        </div>
                        <div class="col-md-3 text-md-end">
                             <div class="mb-2">
                                <span class="badge rounded-pill bg-${statusClass} bg-opacity-10 text-${statusClass} px-3 py-2">
                                    ${booking.booking_status.toUpperCase()}
                                </span>
                             </div>
                            <button class="btn btn-outline-primary btn-sm rounded-pill" onclick="viewTicket('${booking.id}')">View Ticket</button>
                        </div>
                    </div>
                </div>
            </div>
        `}).join('');

    } catch (err) {
        console.error(err);
        container.innerHTML = `<div class="alert alert-danger">Error loading bookings. Please try again later.</div>`;
    }
}

function filterBookings(type) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('onclick').includes(type));
    });
    loadBookings(type);
}

function formatTime(isoString) {
    return new Date(isoString).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }).replace(/\b(am|pm|AM|PM)\s+(am|pm|AM|PM)\b/i, '$1');
}

function formatDate(isoString) {
    return new Date(isoString).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function viewTicket(id) {
    // Implement view logic or redirect to success page with ID
    alert('Booking Details for ' + id);
}

function downloadTicket(id) {
    alert('Downloading Ticket ' + id);
}

function logout() {
    api.logout();
    window.location.href = 'login.html';
}
