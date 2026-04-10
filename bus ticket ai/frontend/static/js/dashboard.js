// Dashboard JavaScript functionality
class DashboardManager {
    constructor() {
        this.bookings = [];
        this.filteredBookings = [];
        this.currentFilter = 'all';
        this.selectedBooking = null;
        this.init();
    }

    init() {
        if (!authManager.requireAuth()) return;
        
        this.loadDashboardData();
        this.setupEventListeners();
    }

    setupEventListeners() {
        // Filter buttons
        document.querySelectorAll('.btn-group .btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                // Remove active class from all buttons
                document.querySelectorAll('.btn-group .btn').forEach(b => b.classList.remove('active'));
                // Add active class to clicked button
                e.target.classList.add('active');
            });
        });

        // Download ticket button
        const downloadBtn = document.getElementById('downloadTicketBtn');
        if (downloadBtn) {
            downloadBtn.addEventListener('click', () => this.downloadTicket());
        }

        // Confirm cancel button
        const confirmCancelBtn = document.getElementById('confirmCancelBtn');
        if (confirmCancelBtn) {
            confirmCancelBtn.addEventListener('click', () => this.confirmCancelBooking());
        }
    }

    async loadDashboardData() {
        try {
            // Load user bookings
            await this.loadUserBookings();
            
            // Update user stats
            this.updateUserStats();
            
            // Display bookings
            this.displayBookings();
            
        } catch (error) {
            console.error('Error loading dashboard data:', error);
            this.showErrorState();
        }
    }

    async loadUserBookings() {
        try {
            const result = await api.getUserBookings();
            this.bookings = result || [];
            this.filteredBookings = [...this.bookings];
            
            // Hide loading, show content
            document.getElementById('bookingsLoading').classList.add('d-none');
            
            if (this.filteredBookings.length > 0) {
                document.getElementById('bookingsList').classList.remove('d-none');
                document.getElementById('bookingsEmpty').classList.add('d-none');
            } else {
                document.getElementById('bookingsList').classList.add('d-none');
                document.getElementById('bookingsEmpty').classList.remove('d-none');
            }
            
        } catch (error) {
            console.error('Error loading bookings:', error);
            throw error;
        }
    }

    updateUserStats() {
        const user = authManager.getCurrentUser();
        if (!user) return;

        // Update stats
        document.getElementById('totalBookings').textContent = this.bookings.length;
        document.getElementById('loyaltyPoints').textContent = user.loyalty_points || 0;
        document.getElementById('membershipLevel').textContent = this.formatMembershipLevel(user.membership_type);
        
        // Count upcoming trips
        const upcomingTrips = this.bookings.filter(booking => {
            const departureDate = new Date(booking.schedule.departure_time);
            return departureDate > new Date() && booking.booking_status === 'confirmed';
        }).length;
        
        document.getElementById('upcomingTrips').textContent = upcomingTrips;
    }

    formatMembershipLevel(membership) {
        const levels = {
            'regular': 'Regular',
            'silver': 'Silver',
            'gold': 'Gold',
            'platinum': 'Platinum'
        };
        return levels[membership] || 'Regular';
    }

    displayBookings() {
        const bookingsList = document.getElementById('bookingsList');
        if (!bookingsList) return;

        if (this.filteredBookings.length === 0) {
            bookingsList.innerHTML = `
                <div class="text-center py-5">
                    <i class="fas fa-ticket-alt fa-4x text-muted mb-3"></i>
                    <h4>No ${this.currentFilter === 'all' ? '' : this.currentFilter} bookings found</h4>
                    <p class="text-muted">
                        ${this.currentFilter === 'all' ? 
                            'You haven\'t made any bookings yet. Start by searching for buses!' : 
                            `You don't have any ${this.currentFilter} bookings.`
                        }
                    </p>
                    <a href="search.html" class="btn btn-primary">
                        <i class="fas fa-search me-2"></i>Search Buses
                    </a>
                </div>
            `;
            return;
        }

        const bookingsHtml = this.filteredBookings.map(booking => this.createBookingCard(booking)).join('');
        bookingsList.innerHTML = bookingsHtml;
    }

    createBookingCard(booking) {
        const departureDate = new Date(booking.schedule.departure_time);
        const arrivalDate = new Date(booking.schedule.arrival_time);
        const isUpcoming = departureDate > new Date();
        const isPast = departureDate < new Date();
        
        const statusClass = this.getStatusClass(booking.booking_status);
        const statusText = this.getStatusText(booking.booking_status);

        return `
            <div class="col-lg-6 mb-4">
                <div class="card booking-card">
                    <div class="card-header d-flex justify-content-between align-items-center">
                        <div>
                            <strong>${booking.booking_reference}</strong>
                            <span class="badge bg-${statusClass} ms-2">${statusText}</span>
                        </div>
                        <small class="text-muted">${formatDate(booking.booking_time)}</small>
                    </div>
                    <div class="card-body">
                        <div class="row mb-3">
                            <div class="col-6">
                                <h6>${booking.schedule.bus.route.source}</h6>
                                <small class="text-muted">${formatTime(departureDate)}</small>
                            </div>
                            <div class="col-6 text-end">
                                <h6>${booking.schedule.bus.route.destination}</h6>
                                <small class="text-muted">${formatTime(arrivalDate)}</small>
                            </div>
                        </div>
                        
                        <div class="row mb-3">
                            <div class="col-6">
                                <small class="text-muted">Passenger</small>
                                <div>${booking.passenger_name}</div>
                            </div>
                            <div class="col-6 text-end">
                                <small class="text-muted">Seats</small>
                                <div>${booking.seat_numbers.join(', ')}</div>
                            </div>
                        </div>
                        
                        <div class="row mb-3">
                            <div class="col-6">
                                <small class="text-muted">Bus Type</small>
                                <div>${booking.schedule.bus.bus_type.replace('_', ' ')}</div>
                            </div>
                            <div class="col-6 text-end">
                                <small class="text-muted">Total Amount</small>
                                <div class="text-success fw-bold">${formatCurrency(booking.final_price)}</div>
                            </div>
                        </div>
                        
                        <div class="d-flex gap-2">
                            <button class="btn btn-sm btn-outline-primary" onclick="dashboard.showBookingDetails('${booking.id}')">
                                <i class="fas fa-eye me-1"></i>View Details
                            </button>
                            ${isUpcoming && booking.booking_status === 'confirmed' ? `
                                <button class="btn btn-sm btn-outline-danger" onclick="dashboard.showCancelModal('${booking.id}')">
                                    <i class="fas fa-times me-1"></i>Cancel
                                </button>
                            ` : ''}
                            ${booking.booking_status === 'confirmed' && isPast ? `
                                <button class="btn btn-sm btn-outline-success" onclick="dashboard.downloadTicket('${booking.id}')">
                                    <i class="fas fa-download me-1"></i>Ticket
                                </button>
                            ` : ''}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    getStatusClass(status) {
        const classMap = {
            'pending': 'warning',
            'confirmed': 'success',
            'cancelled': 'danger',
            'completed': 'info'
        };
        return classMap[status] || 'secondary';
    }

    getStatusText(status) {
        const textMap = {
            'pending': 'Pending',
            'confirmed': 'Confirmed',
            'cancelled': 'Cancelled',
            'completed': 'Completed'
        };
        return textMap[status] || status;
    }

    filterBookings(filter) {
        this.currentFilter = filter;
        
        const now = new Date();
        
        switch (filter) {
            case 'upcoming':
                this.filteredBookings = this.bookings.filter(booking => {
                    const departureDate = new Date(booking.schedule.departure_time);
                    return departureDate > now && booking.booking_status === 'confirmed';
                });
                break;
            case 'completed':
                this.filteredBookings = this.bookings.filter(booking => {
                    const departureDate = new Date(booking.schedule.departure_time);
                    return departureDate < now && booking.booking_status === 'completed';
                });
                break;
            case 'cancelled':
                this.filteredBookings = this.bookings.filter(booking => 
                    booking.booking_status === 'cancelled'
                );
                break;
            default:
                this.filteredBookings = [...this.bookings];
        }
        
        this.displayBookings();
    }

    async showBookingDetails(bookingId) {
        try {
            const booking = this.bookings.find(b => b.id === bookingId);
            if (!booking) {
                showAlert('Booking not found', 'danger');
                return;
            }

            // Get full booking details
            const bookingDetails = await api.getBooking(bookingId);
            this.selectedBooking = bookingDetails;
            
            this.displayBookingDetails();
            showModal('bookingDetailsModal');
            
        } catch (error) {
            showAlert('Error loading booking details', 'danger');
        }
    }

    displayBookingDetails() {
        if (!this.selectedBooking) return;

        const booking = this.selectedBooking;
        const departureDate = new Date(booking.schedule.departure_time);
        const arrivalDate = new Date(booking.schedule.arrival_time);

        const detailsHtml = `
            <div class="row">
                <div class="col-md-8">
                    <h6>Booking Information</h6>
                    <div class="mb-3">
                        <strong>Booking Reference:</strong> ${booking.booking_reference}<br>
                        <strong>Status:</strong> <span class="badge bg-${this.getStatusClass(booking.booking_status)}">${this.getStatusText(booking.booking_status)}</span><br>
                        <strong>Booking Date:</strong> ${formatDate(booking.booking_time)}<br>
                        <strong>Passenger:</strong> ${booking.passenger_name}<br>
                        <strong>Email:</strong> ${booking.passenger_email}<br>
                        <strong>Phone:</strong> ${booking.passenger_phone}
                    </div>
                    
                    <h6>Journey Details</h6>
                    <div class="mb-3">
                        <strong>Route:</strong> ${booking.schedule.bus.route.source} to ${booking.schedule.bus.route.destination}<br>
                        <strong>Departure:</strong> ${formatDate(departureDate)} at ${formatTime(departureDate)}<br>
                        <strong>Arrival:</strong> ${formatDate(arrivalDate)} at ${formatTime(arrivalDate)}<br>
                        <strong>Duration:</strong> ${formatDuration(booking.schedule.bus.route.estimated_duration_hours)}<br>
                        <strong>Bus Type:</strong> ${booking.schedule.bus.bus_type.replace('_', ' ')}<br>
                        <strong>Bus Operator:</strong> ${booking.schedule.bus.agency.name}<br>
                        <strong>Seat Numbers:</strong> ${booking.seat_numbers.join(', ')}
                    </div>
                    
                    <h6>Payment Information</h6>
                    <div class="mb-3">
                        <strong>Base Fare:</strong> ${formatCurrency(booking.base_fare)}<br>
                        <strong>Dynamic Price:</strong> ${formatCurrency(booking.dynamic_price)}<br>
                        <strong>Discount:</strong> ${formatCurrency(booking.discount_amount)}<br>
                        <strong>Total Amount:</strong> <span class="text-success fw-bold">${formatCurrency(booking.final_price)}</span><br>
                        <strong>Payment Status:</strong> <span class="badge bg-${this.getStatusClass(booking.payment_status)}">${this.getStatusText(booking.payment_status)}</span><br>
                        <strong>Loyalty Points Earned:</strong> ${booking.loyalty_points_earned}
                    </div>
                </div>
                
                <div class="col-md-4">
                    <div class="card bg-light">
                        <div class="card-body text-center">
                            <h6>Quick Actions</h6>
                            <div class="d-grid gap-2">
                                ${booking.booking_status === 'confirmed' ? `
                                    <button class="btn btn-primary btn-sm" onclick="dashboard.downloadTicket('${booking.id}')">
                                        <i class="fas fa-download me-1"></i>Download Ticket
                                    </button>
                                    <button class="btn btn-outline-info btn-sm" onclick="dashboard.shareBooking('${booking.id}')">
                                        <i class="fas fa-share me-1"></i>Share Details
                                    </button>
                                ` : ''}
                                ${booking.booking_status === 'confirmed' && departureDate > new Date() ? `
                                    <button class="btn btn-outline-danger btn-sm" onclick="dashboard.showCancelModal('${booking.id}')">
                                        <i class="fas fa-times me-1"></i>Cancel Booking
                                    </button>
                                ` : ''}
                                <button class="btn btn-outline-secondary btn-sm" onclick="dashboard.printTicket('${booking.id}')">
                                    <i class="fas fa-print me-1"></i>Print Ticket
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        const detailsContent = document.getElementById('bookingDetailsContent');
        if (detailsContent) {
            detailsContent.innerHTML = detailsHtml;
        }
    }

    showCancelModal(bookingId) {
        const booking = this.bookings.find(b => b.id === bookingId);
        if (!booking) return;

        this.selectedBooking = booking;
        
        // Reset form
        document.getElementById('cancelReason').value = '';
        
        showModal('cancelBookingModal');
    }

    async confirmCancelBooking() {
        if (!this.selectedBooking) return;

        const reason = document.getElementById('cancelReason').value.trim();
        
        if (!reason) {
            showAlert('Please provide a reason for cancellation', 'warning');
            return;
        }

        try {
            // Show loading
            const confirmBtn = document.getElementById('confirmCancelBtn');
            const originalText = confirmBtn.innerHTML;
            confirmBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Cancelling...';
            confirmBtn.disabled = true;

            // In a real application, you would call the cancel booking API
            // For now, we'll simulate the cancellation
            await new Promise(resolve => setTimeout(resolve, 2000));

            // Reset button
            confirmBtn.innerHTML = originalText;
            confirmBtn.disabled = false;

            hideModal('cancelBookingModal');
            
            showAlert('Booking cancelled successfully', 'success');
            
            // Reload bookings
            await this.loadUserBookings();
            this.updateUserStats();
            this.displayBookings();

        } catch (error) {
            // Reset button
            const confirmBtn = document.getElementById('confirmCancelBtn');
            confirmBtn.innerHTML = 'Cancel Booking';
            confirmBtn.disabled = false;

            showAlert('Error cancelling booking. Please try again.', 'danger');
        }
    }

    downloadTicket(bookingId = null) {
        const booking = bookingId ? 
            this.bookings.find(b => b.id === bookingId) : 
            this.selectedBooking;
        
        if (!booking) {
            showAlert('Booking not found', 'danger');
            return;
        }

        // Generate ticket content
        const ticketContent = this.generateTicketContent(booking);
        
        // Download as PDF (in a real app, you'd use a PDF library)
        const filename = `ticket_${booking.booking_reference}.txt`;
        mainApp.downloadFile(ticketContent, filename);
    }

    generateTicketContent(booking) {
        const departureDate = new Date(booking.schedule.departure_time);
        const arrivalDate = new Date(booking.schedule.arrival_time);

        return `
BUS TICKET - ${booking.booking_reference}
==========================================

PASSENGER INFORMATION
----------------------
Name: ${booking.passenger_name}
Email: ${booking.passenger_email}
Phone: ${booking.passenger_phone}

JOURNEY DETAILS
---------------
Route: ${booking.schedule.bus.route.source} to ${booking.schedule.bus.route.destination}
Departure: ${formatDate(departureDate)} at ${formatTime(departureDate)}
Arrival: ${formatDate(arrivalDate)} at ${formatTime(arrivalDate)}
Duration: ${formatDuration(booking.schedule.bus.route.estimated_duration_hours)}
Bus Type: ${booking.schedule.bus.bus_type.replace('_', ' ')}
Operator: ${booking.schedule.bus.agency.name}
Seat Numbers: ${booking.seat_numbers.join(', ')}

PAYMENT INFORMATION
-------------------
Base Fare: ${formatCurrency(booking.base_fare)}
Dynamic Price: ${formatCurrency(booking.dynamic_price)}
Discount: ${formatCurrency(booking.discount_amount)}
Total Amount: ${formatCurrency(booking.final_price)}
Booking Status: ${this.getStatusText(booking.booking_status)}
Payment Status: ${this.getStatusText(booking.payment_status)}

IMPORTANT INFORMATION
--------------------
1. Please arrive at the boarding point 30 minutes before departure
2. Carry a valid ID proof for verification
3. This ticket is non-transferable
4. Cancellation policy applies as per terms and conditions

Booking Date: ${formatDate(booking.booking_time)}
Booking Reference: ${booking.booking_reference}

For support, contact: support@busticketai.com
==========================================
        `.trim();
    }

    printTicket(bookingId = null) {
        const booking = bookingId ? 
            this.bookings.find(b => b.id === bookingId) : 
            this.selectedBooking;
        
        if (!booking) {
            showAlert('Booking not found', 'danger');
            return;
        }

        // Generate printable ticket HTML
        const ticketHtml = this.generatePrintableTicket(booking);
        
        // Create temporary element and print
        const printWindow = window.open('', '_blank');
        printWindow.document.write(`
            <!DOCTYPE html>
            <html>
            <head>
                <title>Bus Ticket - ${booking.booking_reference}</title>
                <style>
                    body { font-family: Arial, sans-serif; padding: 20px; }
                    .ticket { border: 2px solid #333; padding: 20px; max-width: 600px; margin: 0 auto; }
                    .header { text-align: center; border-bottom: 2px solid #333; padding-bottom: 10px; margin-bottom: 20px; }
                    .section { margin-bottom: 15px; }
                    .label { font-weight: bold; display: inline-block; width: 120px; }
                    .value { display: inline-block; }
                    .footer { text-align: center; margin-top: 30px; font-size: 12px; color: #666; }
                    @media print { body { padding: 0; } }
                </style>
            </head>
            <body>
                ${ticketHtml}
            </body>
            </html>
        `);
        printWindow.document.close();
        printWindow.print();
    }

    generatePrintableTicket(booking) {
        const departureDate = new Date(booking.schedule.departure_time);
        const arrivalDate = new Date(booking.schedule.arrival_time);

        return `
            <div class="ticket">
                <div class="header">
                    <h2>Bus Ticket AI</h2>
                    <h3>${booking.booking_reference}</h3>
                </div>
                
                <div class="section">
                    <h4>Passenger Information</h4>
                    <p><span class="label">Name:</span><span class="value">${booking.passenger_name}</span></p>
                    <p><span class="label">Email:</span><span class="value">${booking.passenger_email}</span></p>
                    <p><span class="label">Phone:</span><span class="value">${booking.passenger_phone}</span></p>
                </div>
                
                <div class="section">
                    <h4>Journey Details</h4>
                    <p><span class="label">Route:</span><span class="value">${booking.schedule.bus.route.source} to ${booking.schedule.bus.route.destination}</span></p>
                    <p><span class="label">Departure:</span><span class="value">${formatDate(departureDate)} at ${formatTime(departureDate)}</span></p>
                    <p><span class="label">Arrival:</span><span class="value">${formatDate(arrivalDate)} at ${formatTime(arrivalDate)}</span></p>
                    <p><span class="label">Duration:</span><span class="value">${formatDuration(booking.schedule.bus.route.estimated_duration_hours)}</span></p>
                    <p><span class="label">Bus Type:</span><span class="value">${booking.schedule.bus.bus_type.replace('_', ' ')}</span></p>
                    <p><span class="label">Operator:</span><span class="value">${booking.schedule.bus.agency.name}</span></p>
                    <p><span class="label">Seats:</span><span class="value">${booking.seat_numbers.join(', ')}</span></p>
                </div>
                
                <div class="section">
                    <h4>Payment Information</h4>
                    <p><span class="label">Total Amount:</span><span class="value">${formatCurrency(booking.final_price)}</span></p>
                    <p><span class="label">Status:</span><span class="value">${this.getStatusText(booking.booking_status)}</span></p>
                </div>
                
                <div class="footer">
                    <p>Thank you for choosing Bus Ticket AI!</p>
                    <p>For support: support@busticketai.com</p>
                </div>
            </div>
        `;
    }

    shareBooking(bookingId = null) {
        const booking = bookingId ? 
            this.bookings.find(b => b.id === bookingId) : 
            this.selectedBooking;
        
        if (!booking) {
            showAlert('Booking not found', 'danger');
            return;
        }

        const shareText = `Bus Ticket - ${booking.booking_reference}\n` +
            `${booking.schedule.bus.route.source} to ${booking.schedule.bus.route.destination}\n` +
            `Date: ${formatDate(booking.schedule.departure_time)}\n` +
            `Passenger: ${booking.passenger_name}\n` +
            `Seats: ${booking.seat_numbers.join(', ')}`;

        mainApp.shareContent(
            'Bus Ticket Details',
            shareText,
            window.location.href
        );
    }

    showErrorState() {
        document.getElementById('bookingsLoading').innerHTML = `
            <div class="text-center py-5">
                <i class="fas fa-exclamation-triangle fa-3x text-warning mb-3"></i>
                <h4>Error Loading Bookings</h4>
                <p class="text-muted">Unable to load your bookings. Please try again.</p>
                <button class="btn btn-primary" onclick="dashboard.loadDashboardData()">
                    <i class="fas fa-redo me-2"></i>Retry
                </button>
            </div>
        `;
    }
}

// Initialize dashboard manager
const dashboard = new DashboardManager();

// Make dashboard globally available
window.dashboard = dashboard;
