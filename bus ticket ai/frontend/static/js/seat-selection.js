const seatSelection = {
    scheduleId: null,
    schedule: null,
    selectedSeats: [],

    init: function () {
        const urlParams = new URLSearchParams(window.location.search);
        this.scheduleId = urlParams.get('scheduleId');

        if (!this.scheduleId) {
            alert('No bus selected');
            window.location.href = 'search.html';
            return;
        }

        // Check Auth using api.js utility
        // But for viewing seats we might allow it? 
        // Backend blocks CreateBooking, so we can allow viewing but block Proceed.
        // Let's allow viewing.

        this.fetchScheduleDetails();
    },

    fetchScheduleDetails: async function () {
        try {
            const response = await api.getSchedule(this.scheduleId);
            this.schedule = response;
            this.renderBusInfo();
            this.renderSeatMap();
        } catch (error) {
            console.error('Error fetching schedule:', error);
            document.getElementById('busInfo').textContent = 'Error loading bus details.';
            document.getElementById('seatMap').innerHTML = '<div class="text-danger">Failed to load seat map.</div>';
        }
    },

    renderBusInfo: function () {
        const s = this.schedule;
        const date = new Date(s.departure_time);

        document.getElementById('busInfo').innerHTML = `
            <strong>${s.bus.agency.name}</strong> • ${s.bus.bus_type.replace('_', ' ').toUpperCase()} • 
            <i class="fas fa-clock fs-6"></i> ${date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        `;

        document.getElementById('summaryRoute').textContent = `${s.bus.route.source} → ${s.bus.route.destination}`;
        document.getElementById('summaryDate').textContent = date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
        document.getElementById('summaryBusType').textContent = s.bus.bus_type.replace('_', ' ');
    },

    renderSeatMap: function () {
        const container = document.getElementById('seatMap');
        if (!container) return;
        container.innerHTML = '';
        
        const seats = this.schedule.seats || [];
        if (!seats.length) {
            container.innerHTML = '<div class="text-muted">No seat configuration found.</div>';
            return;
        }

        // Determine layout dimensions
        let maxRow = 0;
        let maxCol = 0;
        seats.forEach(s => {
            maxRow = Math.max(maxRow, s.row_number || 0);
            maxCol = Math.max(maxCol, s.column_number || 0);
        });

        container.style.display = 'grid';
        container.style.gridTemplateColumns = `repeat(${maxCol + 1}, 1fr)`;
        container.style.gap = '10px';
        container.style.padding = '20px';
        container.style.maxWidth = '400px';
        container.style.margin = '0 auto';

        const localUser = JSON.parse(localStorage.getItem('user') || '{}');
        const isMale = String(localUser.gender || 'male').toLowerCase() === 'male';

        // Inject Styles dynamically if not present
        if (!document.getElementById('pink-seat-styles')) {
            const style = document.createElement('style');
            style.id = 'pink-seat-styles';
            style.innerHTML = `
                .bus-seat.pink-seat { border-color: #ec4899 !important; color: #ec4899 !important; background: rgba(236, 72, 153, 0.05) !important; }
                .bus-seat.pink-seat.selected { background: #ec4899 !important; color: white !important; }
                .bus-seat.pink-seat.woman-occupied { background: rgba(236, 72, 153, 0.2) !important; color: #ec4899 !important; border-color: #ec4899 !important; opacity: 1 !important; }
            `;
            document.head.appendChild(style);
        }

        seats.forEach(seat => {
            const seatDiv = document.createElement('div');
            const seatNumber = String(seat.seat_number);
            const isOccupied = seat.is_occupied;
            const isWomanOccupied = seat.is_woman_occupied;
            const isPink = seat.is_pink_seat || seat.is_dynamic_women_only || seat.seat_type === 'ladies_only';
            const isSelected = this.selectedSeats.includes(seatNumber);
            
            seatDiv.className = 'bus-seat';
            seatDiv.style.gridRow = (seat.row_number || 0) + 1;
            seatDiv.style.gridColumn = (seat.column_number || 0) + 1;
            
            if (isOccupied) {
                seatDiv.classList.add('occupied');
                if (isWomanOccupied) seatDiv.classList.add('pink-seat', 'woman-occupied');
            } else if (isPink) {
                seatDiv.classList.add('pink-seat');
                seatDiv.title = seat.women_only_reason || 'Reserved for women';
            }

            if (isSelected) {
                seatDiv.classList.add('selected');
                if (!isMale) seatDiv.classList.add('pink-seat');
            }

            seatDiv.textContent = seat.seat_number;

            if (!isOccupied) {
                seatDiv.onclick = () => {
                    if (isPink && isMale) {
                        alert('This seat is reserved for female passengers for safety and privacy.');
                        return;
                    }
                    this.toggleSeat(seat.seat_number, seatDiv);
                };
            }

            container.appendChild(seatDiv);
        });
    },

    toggleSeat: function (seatNumber, element) {
        const index = this.selectedSeats.indexOf(seatNumber);

        if (index === -1) {
            if (this.selectedSeats.length >= 6) {
                alert('You can select maximum 6 seats');
                return;
            }
            this.selectedSeats.push(seatNumber);
            element.classList.add('selected');
        } else {
            this.selectedSeats.splice(index, 1);
            element.classList.remove('selected');
        }

        this.updateSummary();
    },

    updateSummary: function () {
        const count = this.selectedSeats.length;
        const basePrice = parseFloat(this.schedule.base_price);
        const total = basePrice * count;

        document.getElementById('summarySeats').textContent = this.selectedSeats.join(', ') || '-';
        document.getElementById('summaryBaseFare').textContent = `₹${basePrice}`;
        document.getElementById('summaryTotal').textContent = `₹${total}`;

        document.getElementById('btnProceed').disabled = count === 0;
    }
};

// Global Functions
function showPassengerForm() {
    // Check Auth
    if (!localStorage.getItem('user')) {
        alert('Please login to continue booking');
        // Redirect to login or show login modal
        // For now:
        window.location.href = 'login.html?redirect=' + encodeURIComponent(window.location.href);
        return;
    }

    const modal = new bootstrap.Modal(document.getElementById('passengerModal'));
    modal.show();

    // Auto-fill user details if available
    const user = JSON.parse(localStorage.getItem('user'));
    if (user) {
        document.getElementById('pEmail').value = user.email || '';
        document.getElementById('pName').value = (user.first_name + ' ' + user.last_name).trim() || '';
        document.getElementById('pPhone').value = user.phone || '';
    }
}

async function submitBooking() {
    const name = document.getElementById('pName').value;
    const email = document.getElementById('pEmail').value;
    const phone = document.getElementById('pPhone').value;

    if (!name || !email || !phone) {
        alert('Please fill all details');
        return;
    }

    // Prepare data for summary page
    const busData = {
        schedule_id: seatSelection.scheduleId,
        source: seatSelection.schedule.bus.route.source,
        destination: seatSelection.schedule.bus.route.destination,
        departure_time: seatSelection.schedule.departure_time,
        arrival_time: seatSelection.schedule.arrival_time,
        operator_name: seatSelection.schedule.bus.agency.name,
        bus_type: seatSelection.schedule.bus.bus_type,
        base_price: seatSelection.schedule.base_price
    };

    localStorage.setItem('selectedBus', JSON.stringify(busData));
    localStorage.setItem('selectedSeats', JSON.stringify(seatSelection.selectedSeats));
    localStorage.setItem('passengerData', JSON.stringify({ name, email, phone }));

    // Redirect to Summary Page
    window.location.href = 'booking-summary.html';
}

document.addEventListener('DOMContentLoaded', () => {
    seatSelection.init();
});
