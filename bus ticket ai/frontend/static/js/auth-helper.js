// Authentication Helper for SmartBus
class AuthHelper {
    constructor() {
        this.baseURL = '';
        this.refreshingToken = false;
    }

    // Get current access token
    getAccessToken() {
        return localStorage.getItem('accessToken');
    }

    // Get current refresh token
    getRefreshToken() {
        return localStorage.getItem('refreshToken');
    }

    // Store tokens
    setTokens(accessToken, refreshToken) {
        localStorage.setItem('accessToken', accessToken);
        localStorage.setItem('refreshToken', refreshToken);
    }

    // Clear tokens
    clearTokens() {
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        localStorage.removeItem('user');
    }

    // Check if token is expired (simple check)
    isTokenExpired(token) {
        if (!token) return true;
        
        try {
            // Decode JWT payload (simple decode without verification for client-side)
            const payload = JSON.parse(atob(token.split('.')[1]));
            const currentTime = Date.now() / 1000;
            return payload.exp < currentTime;
        } catch (e) {
            return true; // If we can't decode, assume expired
        }
    }

    // Refresh access token
    async refreshAccessToken() {
        if (this.refreshingToken) {
            // Wait for ongoing refresh
            while (this.refreshingToken) {
                await new Promise(resolve => setTimeout(resolve, 100));
            }
            return this.getAccessToken();
        }

        this.refreshingToken = true;
        const refreshToken = this.getRefreshToken();

        if (!refreshToken) {
            this.clearTokens();
            window.location.href = '/login.html';
            return null;
        }

        try {
            const response = await fetch('/api/auth/refresh/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    refresh: refreshToken
                })
            });

            if (response.ok) {
                const data = await response.json();
                this.setTokens(data.access, refreshToken);
                this.refreshingToken = false;
                return data.access;
            } else {
                // Refresh failed, clear tokens and redirect to login
                this.clearTokens();
                window.location.href = '/login.html';
                return null;
            }
        } catch (error) {
            console.error('Token refresh failed:', error);
            this.clearTokens();
            window.location.href = '/login.html';
            return null;
        }
    }

    // Make authenticated API call with automatic token refresh
    async makeAuthenticatedRequest(url, options = {}) {
        let token = this.getAccessToken();

        // If no token or token is expired, try to refresh
        if (!token || this.isTokenExpired(token)) {
            token = await this.refreshAccessToken();
            if (!token) {
                return null; // Redirect to login happened
            }
        }

        // Set up headers with authentication
        const headers = {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
            ...options.headers
        };

        // Make the request
        try {
            const response = await fetch(url, {
                ...options,
                headers
            });

            // If we get a 401, try to refresh token once
            if (response.status === 401) {
                const newToken = await this.refreshAccessToken();
                if (newToken) {
                    // Retry the request with new token
                    return fetch(url, {
                        ...options,
                        headers: {
                            ...headers,
                            'Authorization': `Bearer ${newToken}`
                        }
                    });
                }
            }

            return response;
        } catch (error) {
            console.error('API request failed:', error);
            throw error;
        }
    }

    // Logout user
    async logout() {
        try {
            // Call logout endpoint to invalidate refresh token
            await fetch('/api/auth/logout/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${this.getAccessToken()}`
                },
                body: JSON.stringify({
                    refresh: this.getRefreshToken()
                })
            });
        } catch (error) {
            console.error('Logout API call failed:', error);
        } finally {
            // Always clear local data and redirect
            this.clearTokens();
            window.location.href = '/login.html';
        }
    }

    // Get current user
    getCurrentUser() {
        try {
            return JSON.parse(localStorage.getItem('user') || '{}');
        } catch (e) {
            return {};
        }
    }

    // Check if user is authenticated
    isAuthenticated() {
        const token = this.getAccessToken();
        return token && !this.isTokenExpired(token);
    }

    // Check if user is female (for women's safety features)
    isFemaleUser() {
        const user = this.getCurrentUser();
        return user.gender === 'female';
    }
}

// Create global instance
window.authHelper = new AuthHelper();

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
    module.exports = AuthHelper;
}
