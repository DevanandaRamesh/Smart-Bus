// Auth Guard - Protecing routes and managing auth state
(function () {
    const protectedPages = [
        'dashboard.html',
        'seat-selection.html',
        'booking-summary.html',
        'payment.html',
        'booking-success.html',
        'my-bookings.html',
        'profile.html',
        'bus-owner-dashboard.html'
    ];

    const adminPages = [
        'buses.html',
        'routes.html',
        'pricing-ai.html',
        'operators.html',
        'reports.html'
    ];

    const path = window.location.pathname;
    const currentPage = path.split('/').pop() || 'index.html';
    const isInsideAdminPortal = path.includes('/admin/') || path.includes('/admin-portal/');

    const userStr = localStorage.getItem('user');
    const token = localStorage.getItem('accessToken');
    const isLoggedIn = userStr && token;
    const user = isLoggedIn ? JSON.parse(userStr) : null;

    // 1. Automatic Redirect based on role
    // Send non-users away from the regular dashboard to their correct portal
    if (currentPage === 'dashboard.html' && user) {
        const userRole = user.role;
        if (userRole === 'admin' || user.is_superuser) {
            window.location.href = 'admin.html';
            return;
        } else if (userRole === 'bus_owner' || (user.is_staff && !user.is_superuser)) {
            window.location.href = 'bus-owner-dashboard.html';
            return;
        }
    }

    // 2. Protection Logic
    if (protectedPages.includes(currentPage) && !isInsideAdminPortal && !isLoggedIn) {
        console.warn('Access denied. Redirecting to login...');
        window.location.href = '/login.html?redirect=' + encodeURIComponent(currentPage);
        return;
    }

    // Admin Protection
    if (isInsideAdminPortal || adminPages.includes(currentPage)) {
        if (!isLoggedIn) {
            window.location.href = '/login.html?redirect=' + encodeURIComponent(path);
            return;
        }
        if (user && !user.is_staff && !user.is_superuser) {
            console.error('Admin access denied.');
            alert('Access Denied: You do not have administrator privileges.');
            window.location.href = '/index.html';
            return;
        }
    }

    // 2. Navbar State Management (runs on every page)
    document.addEventListener('DOMContentLoaded', () => {
        // Inject Premium Dropdown Styles
        if (!document.getElementById('premium-auth-styles')) {
            const style = document.createElement('style');
            style.id = 'premium-auth-styles';
            style.textContent = `
                .user-dropdown {
                    position: relative;
                    display: inline-block;
                }
                .user-trigger {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    padding: 8px 16px;
                    background: #fff;
                    border: 1px solid #e5e7eb;
                    border-radius: 50px;
                    cursor: pointer;
                    transition: all 0.3s ease;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.05);
                }
                .user-trigger:hover {
                    border-color: #4F46E5;
                    box-shadow: 0 4px 12px rgba(79, 70, 229, 0.1);
                }
                .user-avatar {
                    width: 32px;
                    height: 32px;
                    background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%);
                    color: white;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 14px;
                }
                .user-name {
                    font-weight: 600;
                    color: #1f2937;
                    font-size: 14px;
                }
                .user-menu {
                    position: absolute;
                    top: calc(100% + 8px);
                    right: 0;
                    width: 240px;
                    background: white;
                    border-radius: 16px;
                    box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1);
                    border: 1px solid #f3f4f6;
                    padding: 8px;
                    display: none;
                    z-index: 9999;
                    animation: slideDown 0.2s ease-out;
                }
                .user-menu.active {
                    display: block;
                }
                @keyframes slideDown {
                    from { opacity: 0; transform: translateY(-10px); }
                    to { opacity: 1; transform: translateY(0); }
                }
                .user-info {
                    padding: 12px 16px;
                    border-bottom: 1px solid #f3f4f6;
                    margin-bottom: 8px;
                }
                .user-fullname {
                    display: block;
                    font-weight: 700;
                    color: #111827;
                    font-size: 15px;
                }
                .user-email {
                    display: block;
                    font-size: 12px;
                    color: #6b7280;
                }
                .user-item {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    padding: 10px 16px;
                    color: #4b5563;
                    text-decoration: none !important;
                    font-size: 14px;
                    font-weight: 500;
                    border-radius: 8px;
                    transition: all 0.2s ease;
                    width: 100%;
                    background: none;
                    border: none;
                    text-align: left;
                    cursor: pointer;
                }
                .user-item:hover {
                    background: #f9fafb;
                    color: #4F46E5;
                }
                .user-item i {
                    width: 18px;
                    color: #9ca3af;
                }
                .user-item:hover i {
                    color: #4F46E5;
                }
                .logout-item {
                    color: #ef4444;
                }
                .logout-item:hover {
                    background: #fef2f2;
                    color: #ef4444;
                }
                .logout-item i {
                    color: #ef4444;
                }
            `;
            document.head.appendChild(style);
        }

        const authButtons = document.querySelectorAll('.nav-auth-buttons, .auth-buttons');
        const user = isLoggedIn ? JSON.parse(userStr) : null;

        authButtons.forEach(container => {
            if (isLoggedIn) {
                container.innerHTML = `
                    <div class="user-dropdown">
                        <div class="user-trigger" id="userTrigger">
                            <div class="user-avatar">
                                <i class="fas fa-user"></i>
                            </div>
                            <span class="user-name">${user.first_name || 'Account'}</span>
                            <i class="fas fa-chevron-down" style="font-size: 10px; color: #9ca3af;"></i>
                        </div>
                        <div class="user-menu" id="userMenu">
                            <div class="user-info">
                                <span class="user-fullname">${user.first_name} ${user.last_name || ''}</span>
                                <span class="user-email">${user.email}</span>
                            </div>
                            ${user.is_superuser ?
                        `<a class="user-item" href="/admin.html" style="color: #4F46E5; font-weight: 700;">
                                    <i class="fas fa-user-shield"></i> Admin Portal
                                 </a>` : ''}
                            ${user.is_staff && !user.is_superuser ?
                        `<a class="user-item" href="/bus-owner-dashboard.html" style="color: #4F46E5; font-weight: 700;">
                                    <i class="fas fa-bus"></i> Bus Owner Portal
                                 </a>` : ''}
                            <a class="user-item" href="/dashboard.html"><i class="fas fa-tachometer-alt"></i> Dashboard</a>
                            <a class="user-item" href="/my-bookings.html"><i class="fas fa-ticket-alt"></i> My Bookings</a>
                            <a class="user-item" href="/profile.html"><i class="fas fa-user-circle"></i> Profile Setting</a>
                            <button class="user-item logout-item" id="logoutBtn"><i class="fas fa-sign-out-alt"></i> Sign out</button>
                        </div>
                    </div>
                `;

                const trigger = container.querySelector('#userTrigger');
                const menu = container.querySelector('#userMenu');
                const logoutBtn = container.querySelector('#logoutBtn');

                if (trigger && menu) {
                    trigger.onclick = (e) => {
                        e.stopPropagation();
                        menu.classList.toggle('active');
                    };

                    document.addEventListener('click', () => {
                        menu.classList.remove('active');
                    });
                }

                if (logoutBtn) {
                    logoutBtn.onclick = async () => {
                        try {
                            const refreshStr = localStorage.getItem('refreshToken');
                            const accessStr = localStorage.getItem('accessToken') || localStorage.getItem('access_token') || localStorage.getItem('token');
                            
                            const payload = refreshStr ? { refresh: refreshStr } : {};
                            
                            await fetch('/api/auth/logout/', {
                                method: 'POST',
                                headers: {
                                    'Content-Type': 'application/json',
                                    ...(accessStr ? { 'Authorization': `Bearer ${accessStr}` } : {})
                                },
                                body: JSON.stringify(payload)
                            });
                        } catch (e) {
                            console.error('Backend logout failed or was unreachable', e);
                        } finally {
                            localStorage.clear();
                            window.location.href = '/index.html';
                        }
                    };
                }
            }
        });
    });
})();
