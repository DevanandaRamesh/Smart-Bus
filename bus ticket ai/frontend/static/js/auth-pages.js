// SmartBus Authentication JavaScript - Fixed & Enhanced
document.addEventListener('DOMContentLoaded', function () {

    // Register Form Handlers - Bind to BOTH forms
    const userRegisterForm = document.getElementById('registerForm');
    const busOwnerRegisterForm = document.getElementById('busOwnerRegisterForm');
    
    if (userRegisterForm) {
        userRegisterForm.addEventListener('submit', handleRegister);
    }
    
    if (busOwnerRegisterForm) {
        busOwnerRegisterForm.addEventListener('submit', handleRegister);
    }

    // Login Form Handler
    const loginForm = document.getElementById('loginForm') || document.getElementById('busOwnerLoginForm');
    if (loginForm) {
        loginForm.addEventListener('submit', handleLogin);
    }

    // Initialize form validations
    initializeFormValidations();
    initializeLoginRoleSelection();
    syncAuthRedirectLinks();
});

// Password Toggle Function
window.togglePassword = function (fieldId) {
    const field = document.getElementById(fieldId);
    const toggleBtn = field.nextElementSibling;
    const icon = toggleBtn.querySelector('i');

    if (field.type === 'password') {
        field.type = 'text';
        icon.classList.remove('fa-eye');
        icon.classList.add('fa-eye-slash');
    } else {
        field.type = 'password';
        icon.classList.remove('fa-eye-slash');
        icon.classList.add('fa-eye');
    }
};

// Get CSRF token from cookie (works even when page is not rendered by Django template engine)
function getCsrfToken() {
    const cookieValue = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='));
    if (cookieValue) return cookieValue.split('=')[1];
    // Fallback: try DOM hidden input
    const domToken = document.querySelector('[name=csrfmiddlewaretoken]');
    return domToken ? domToken.value : '';
}

function getRedirectParam() {
    return sanitizeRedirect(window.location.search ? new URLSearchParams(window.location.search).get('redirect') || '' : '');
}

function buildLoginRedirectUrl(role) {
    const target = new URL('/login.html', window.location.origin);
    const normalizedRole = normalizeRequestedRole(role);
    const redirect = getRedirectParam();

    if (normalizedRole) {
        target.searchParams.set('role', normalizedRole);
    }
    if (redirect) {
        target.searchParams.set('redirect', redirect);
    }

    return `${target.pathname}${target.search}`;
}

function normalizeRequestedRole(value) {
    const normalized = String(value || '').trim().toLowerCase();
    if (normalized === 'bus_owner' || normalized === 'owner' || normalized === 'operator') {
        return 'bus_owner';
    }
    return normalized === 'user' || normalized === 'passenger' ? 'user' : '';
}

function getRequestedRoleParam() {
    if (!window.location.search) return '';
    const params = new URLSearchParams(window.location.search);
    return normalizeRequestedRole(
        params.get('role')
        || params.get('profile')
        || params.get('account_type')
        || ''
    );
}

function sanitizeRedirect(value) {
    const redirect = String(value || '').trim();
    if (!redirect) return '';
    if (/^https?:/i.test(redirect) || redirect.startsWith('//')) {
        return '';
    }
    if (!/^[A-Za-z0-9._\-/?=&%#]+$/.test(redirect)) {
        return '';
    }
    return redirect;
}

function syncAuthRedirectLinks() {
    const redirect = getRedirectParam();
    const role = getRequestedRoleParam();

    document.querySelectorAll('a[href*="register.html"], a[href*="login.html"]').forEach((link) => {
        const href = link.getAttribute('href');
        if (!href) return;
        const target = new URL(href, window.location.origin);
        if (redirect) {
            target.searchParams.set('redirect', redirect);
        }
        if (role && !target.searchParams.get('role')) {
            target.searchParams.set('role', role);
        }
        link.setAttribute('href', `${target.pathname}${target.searchParams.toString() ? `?${target.searchParams.toString()}` : ''}`);
    });
}

function persistAuthSession(result) {
    if (!result || !result.access || !result.refresh) {
        return;
    }

    if (window.authHelper && typeof window.authHelper.setTokens === 'function') {
        window.authHelper.setTokens(result.access, result.refresh);
    } else {
        localStorage.setItem('accessToken', result.access);
        localStorage.setItem('refreshToken', result.refresh);
    }

    if (result.user) {
        localStorage.setItem('user', JSON.stringify(result.user));
    }
}

function initializeLoginRoleSelection() {
    const selector = document.getElementById('loginRoleSelector');
    if (!selector) return;

    const helper = document.getElementById('loginRoleHelper');
    const hiddenRole = document.getElementById('preferredRole');
    const roleButtons = Array.from(selector.querySelectorAll('[data-login-role]'));

    const applyRole = (role) => {
        const normalizedRole = normalizeRequestedRole(role) || 'user';
        roleButtons.forEach((button) => {
            const isActive = button.dataset.loginRole === normalizedRole;
            button.classList.toggle('active', isActive);
            button.setAttribute('aria-pressed', isActive ? 'true' : 'false');
        });
        if (hiddenRole) {
            hiddenRole.value = normalizedRole;
        }
        if (helper) {
            helper.textContent = normalizedRole === 'bus_owner'
                ? 'Bus owners sign in here and will be redirected to the operator dashboard after login.'
                : 'Passengers can log in here to access bookings, saved routes, loyalty points, and trip updates.';
        }

        const targetUrl = new URL(window.location.href);
        targetUrl.searchParams.set('role', normalizedRole);
        window.history.replaceState({}, '', `${targetUrl.pathname}?${targetUrl.searchParams.toString()}`);
    };

    roleButtons.forEach((button) => {
        button.addEventListener('click', () => applyRole(button.dataset.loginRole));
    });

    applyRole(getRequestedRoleParam() || 'user');
}

function normalizePhone(phone) {
    const digits = String(phone || '').replace(/\D/g, '');
    if (digits.length === 10) return digits;
    if (digits.length === 12 && digits.startsWith('91')) return digits.slice(2);
    return digits;
}

function splitFullName(fullName) {
    const parts = String(fullName || '')
        .trim()
        .split(/\s+/)
        .filter(Boolean);

    if (!parts.length) {
        return { firstName: '', lastName: '' };
    }

    return {
        firstName: parts[0],
        lastName: parts.slice(1).join(' '),
    };
}

function getFeedbackTargets() {
    return {
        loginMessage: document.getElementById('error-msg'),
        registerError: document.getElementById('error-alert'),
        registerErrorText: document.getElementById('error-text'),
        registerSuccess: document.getElementById('success-alert'),
        registerSuccessText: document.getElementById('success-text'),
    };
}

function hideFeedback() {
    const targets = getFeedbackTargets();
    if (targets.loginMessage) {
        targets.loginMessage.style.display = 'none';
        targets.loginMessage.textContent = '';
        targets.loginMessage.style.color = '#ef4444';
    }
    if (targets.registerError) targets.registerError.style.display = 'none';
    if (targets.registerSuccess) targets.registerSuccess.style.display = 'none';
}

function extractErrorMessage(result, fallbackMessage) {
    if (!result) return fallbackMessage;
    if (typeof result === 'string') return result;

    const explicit =
        result.detail ||
        result.error ||
        result.message ||
        result.non_field_errors?.[0];
    if (explicit) return explicit;

    const firstKey = Object.keys(result)[0];
    if (!firstKey) return fallbackMessage;

    const fieldValue = result[firstKey];
    if (Array.isArray(fieldValue)) return fieldValue[0];
    if (typeof fieldValue === 'string') return fieldValue;
    if (fieldValue && typeof fieldValue === 'object') {
        const nestedKey = Object.keys(fieldValue)[0];
        const nestedValue = fieldValue[nestedKey];
        if (Array.isArray(nestedValue)) return nestedValue[0];
        if (typeof nestedValue === 'string') return nestedValue;
    }

    return fallbackMessage;
}

// Handle Registration
async function handleRegister(e) {
    e.preventDefault();

    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    const isBusOwnerRegistration = e.target.id === 'busOwnerRegisterForm';

    // Get CSRF token from cookie
    const csrfToken = getCsrfToken();
    hideFeedback();

    // Validate form
    if (!validateRegisterForm(data, isBusOwnerRegistration)) {
        return;
    }

    // Show loading state
    const submitBtn = e.target.querySelector('button[type="submit"]');
    const originalText = submitBtn.innerHTML;
    submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating Account...';
    submitBtn.disabled = true;

    try {
        const endpoint = '/api/auth/register/'; // Use same endpoint for both
        const fullName = splitFullName(data.fullName);
        const firstName = isBusOwnerRegistration ? fullName.firstName : (data.firstName || '').trim();
        const lastName = isBusOwnerRegistration ? fullName.lastName : (data.lastName || '').trim();
        const normalizedEmail = String(data.email || '').trim().toLowerCase();
        const payload = {
            username: normalizedEmail,
            email: normalizedEmail,
            password: data.password,
            password_confirm: data.confirmPassword,
            first_name: firstName,
            last_name: lastName,
            gender: data.gender || 'prefer_not_to_say',
            phone: normalizePhone(data.phone),
            role: isBusOwnerRegistration ? 'bus_owner' : 'user',
        };

        if (data.dob) {
            payload.date_of_birth = data.dob;
        }

        if (isBusOwnerRegistration) {
            payload.company_name = (data.companyName || '').trim();
            payload.gst_number = (data.gstNumber || '').trim();
            payload.state = data.state || '';
        }

        // Call API
        console.log('Sending registration request...');
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
            },
            body: JSON.stringify(payload)
        });

        // Check if response is JSON before parsing
        const contentType = response.headers.get('content-type');
        let result;
        
        if (contentType && contentType.includes('application/json')) {
            result = await response.json();
        } else {
            // If not JSON, get text and try to parse
            const text = await response.text();
            console.error('Non-JSON response:', text);
            try {
                result = JSON.parse(text);
            } catch (e) {
                throw new Error('Server returned non-JSON response');
            }
        }

        if (response.ok) {
            // Show success message
            showSuccessModal(
                isBusOwnerRegistration
                    ? 'Operator account created successfully. Please log in to continue.'
                    : 'Account created successfully! Redirecting to login...'
            );

            // Reset form
            e.target.reset();
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;

            // Redirect to login after 2 seconds
            setTimeout(() => {
                window.location.href = buildLoginRedirectUrl(isBusOwnerRegistration ? 'bus_owner' : 'user');
            }, 2000);
        } else {
            // Show error
            const errorMessage = extractErrorMessage(result, 'Registration failed');
            showError(errorMessage);
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;
        }
    } catch (error) {
        console.error('Registration error:', error);
        showError('Network error. Please try again.');
        submitBtn.innerHTML = originalText;
        submitBtn.disabled = false;
    }
}

// Handle Login
async function handleLogin(e) {
    e.preventDefault();

    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());

    // Get CSRF token from cookie
    const csrfToken = getCsrfToken();
    const errorMsg = document.getElementById('error-msg');

    hideFeedback();
    if (errorMsg) errorMsg.style.display = 'none';

    if (!data.email || !data.password) {
        showError('Please enter both email and password.');
        return;
    }

    const submitBtn = e.target.querySelector('.auth-btn');
    const originalContent = submitBtn.innerHTML;
    submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Authenticating...';
    submitBtn.disabled = true;

    try {
        // For now, use the regular auth endpoint but ensure proper role handling
        // TODO: Create dedicated bus owner login endpoint
        const endpoint = '/api/auth/login/';

        // Call API with CSRF token
        console.log('Sending login request...');
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
            },
            body: JSON.stringify({
                email: String(data.email || '').trim().toLowerCase(),
                password: data.password,
            })
        });

        // Check if response is JSON before parsing
        const contentType = response.headers.get('content-type');
        let result;
        
        if (contentType && contentType.includes('application/json')) {
            result = await response.json();
        } else {
            // If not JSON, get text and try to parse
            const text = await response.text();
            console.error('Non-JSON response:', text);
            try {
                result = JSON.parse(text);
            } catch (e) {
                throw new Error('Server returned non-JSON response');
            }
        }

        if (response.ok) {
            // Store tokens and user data using auth helper
            persistAuthSession(result);

            showSuccess('Login successful! Redirecting...');

            // Redirect based on user role
            let redirectUrl = getRedirectParam();

            if (!redirectUrl) {
                // Use role field as single source of truth
                const userRole = result.user.role;        // 'user', 'bus_owner', or 'admin'
                const isSuperuser = result.user.is_superuser;
                const isStaff = result.user.is_staff;

                // For bus owners, ensure they go to bus owner dashboard
                if (userRole === 'bus_owner') {
                    redirectUrl = '/bus-owner-dashboard/';
                } else if (userRole === 'admin' || isSuperuser) {
                    redirectUrl = '/admin.html';
                } else if (isStaff && !isSuperuser) {
                    // Staff users who are not superusers are likely bus owners
                    redirectUrl = '/bus-owner-dashboard/';
                } else {
                    redirectUrl = 'dashboard.html';
                }
            }

            setTimeout(() => {
                window.location.href = redirectUrl;
            }, 1000);
        } else {
            // Show error
            const errorMessage = extractErrorMessage(result, 'Invalid email or password');
            showError(errorMessage);
        }
    } catch (error) {
        console.error('Login error:', error);
        showError('Network error. Please try again.');
    } finally {
        submitBtn.innerHTML = originalContent;
        submitBtn.disabled = false;
    }
}

// Helper: Validate Register Form
function validateRegisterForm(data, isBusOwnerRegistration) {
    if (isBusOwnerRegistration) {
        if (!String(data.fullName || '').trim()) {
            showError('Please enter your full name');
            return false;
        }
        if (!String(data.companyName || '').trim()) {
            showError('Please enter the company or agency name');
            return false;
        }
        if (!String(data.state || '').trim()) {
            showError('Please select the operating state');
            return false;
        }
    } else {
        if (!String(data.firstName || '').trim()) {
            showError('Please enter your first name');
            return false;
        }
        if (!String(data.lastName || '').trim()) {
            showError('Please enter your last name');
            return false;
        }
    }

    if (!data.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(data.email).trim())) {
        showError('Please enter a valid email address');
        return false;
    }
    const normalizedPhone = normalizePhone(data.phone);
    if (!normalizedPhone || normalizedPhone.length !== 10) {
        showError('Please enter a valid 10-digit phone number');
        return false;
    }
    if (!data.password || data.password.length < 8) {
        showError('Password must be at least 8 characters long');
        return false;
    }
    if (data.password !== data.confirmPassword) {
        showError('Passwords do not match');
        return false;
    }
    return true;
}

// Helper: Show Success Modal / Message
function showSuccessModal(msg) {
    showSuccess(msg);
}

// Helper: Show Error
function showError(msg) {
    const targets = getFeedbackTargets();
    hideFeedback();

    if (targets.loginMessage) {
        targets.loginMessage.textContent = msg;
        targets.loginMessage.style.display = 'block';
        targets.loginMessage.style.color = '#ef4444';
        targets.loginMessage.classList.add('shake');
        setTimeout(() => targets.loginMessage.classList.remove('shake'), 500);
        return;
    }

    if (targets.registerError && targets.registerErrorText) {
        targets.registerErrorText.textContent = msg;
        targets.registerError.style.display = 'block';
        targets.registerError.classList.add('shake');
        targets.registerError.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        setTimeout(() => targets.registerError.classList.remove('shake'), 500);
        return;
    }

    alert(msg);
}

// Helper: Show Success
function showSuccess(msg) {
    const targets = getFeedbackTargets();
    hideFeedback();

    if (targets.loginMessage) {
        targets.loginMessage.textContent = msg;
        targets.loginMessage.style.display = 'block';
        targets.loginMessage.style.color = '#10b981';
        return;
    }

    if (targets.registerSuccess && targets.registerSuccessText) {
        targets.registerSuccessText.textContent = msg;
        targets.registerSuccess.style.display = 'block';
        targets.registerSuccess.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        return;
    }

    alert(msg);
}

function initializeFormValidations() {
    // Optional: Add more real-time validation if needed
}
