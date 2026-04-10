// Global Authentication Manager
class AuthManager {
    constructor() {
        this.user = JSON.parse(localStorage.getItem('user') || 'null');
        this.token = localStorage.getItem('accessToken');
    }

    isAuthenticated() {
        return !!this.token && !!this.user;
    }

    getCurrentUser() {
        return this.user;
    }

    requireAuth() {
        if (!this.isAuthenticated()) {
            window.location.href = 'login.html';
            return false;
        }
        return true;
    }

    logout() {
        localStorage.removeItem('user');
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        window.location.href = 'login.html';
    }

    updateUI() {
        const user = this.getCurrentUser();
        if (user) {
            const userNameEls = document.querySelectorAll('.user-name-display');
            userNameEls.forEach(el => {
                el.textContent = user.first_name || user.email;
            });

            const guestEls = document.querySelectorAll('.guest-only');
            guestEls.forEach(el => el.style.display = 'none');

            const authEls = document.querySelectorAll('.auth-only');
            authEls.forEach(el => el.style.display = 'block');
        } else {
            const guestEls = document.querySelectorAll('.guest-only');
            guestEls.forEach(el => el.style.display = 'block');

            const authEls = document.querySelectorAll('.auth-only');
            authEls.forEach(el => el.style.display = 'none');
        }
    }
}

const authManager = new AuthManager();
window.authManager = authManager;

// Global logout helper
window.logout = () => authManager.logout();
