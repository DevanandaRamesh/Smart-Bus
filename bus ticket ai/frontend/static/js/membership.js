document.addEventListener('DOMContentLoaded', async () => {
    if (!window.api || !window.api.isAuthenticated()) {
        return
    }

    const heroBadge = document.getElementById('membership-badge')
    const heroNote = document.getElementById('membership-hero-note')
    const heroLoyalty = document.getElementById('membership-loyalty')
    const planCards = Array.from(document.querySelectorAll('.plan-card[data-plan]'))
    const planButtons = Array.from(document.querySelectorAll('.plan-action[data-plan]'))

    let membershipState = null

    function setMembershipPaymentDraft(draft) {
        sessionStorage.setItem('membershipPurchaseDraft', JSON.stringify(draft))
    }

    function renderMembership(data) {
        membershipState = data
        const plans = Array.isArray(data?.plans) ? data.plans : []
        const planMap = plans.reduce((accumulator, plan) => {
            accumulator[plan.id] = plan
            return accumulator
        }, {})

        const currentPlanId = data?.membership_type || 'regular'
        const currentPlan = planMap[currentPlanId] || {}

        if (heroBadge) heroBadge.textContent = data?.membership_label || `${String(currentPlanId).toUpperCase()} Member`
        if (heroNote) heroNote.textContent = currentPlan.hero_note || currentPlan.description || 'Membership pricing is active on your bookings.'
        if (heroLoyalty) heroLoyalty.textContent = `You have ${data?.loyalty_points ?? 0} loyalty points`

        planCards.forEach((card) => {
            const planId = card.dataset.plan
            const plan = planMap[planId] || {}
            const priceValue = card.querySelector('[data-plan-price-value]')
            const button = card.querySelector('.plan-action[data-plan]')
            const numericPrice = Number(plan.monthly_price ?? card.dataset.planPrice ?? 0)
            const isCurrent = planId === currentPlanId

            if (priceValue) {
                priceValue.textContent = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(numericPrice)
            }

            if (button) {
                button.disabled = isCurrent
                if (isCurrent) {
                    button.textContent = plan.active_label || 'Current Plan'
                } else if (numericPrice > 0) {
                    button.textContent = `Continue to Payment • ₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(numericPrice)}`
                } else {
                    button.textContent = plan.action_label || `Switch to ${plan.title || planId}`
                }
            }

            card.classList.toggle('active', isCurrent)
        })
    }

    async function refreshMembership() {
        const data = await api.getMembershipDetails()
        renderMembership(data)
    }

    async function activateFreePlan(planId) {
        const button = planButtons.find((item) => item.dataset.plan === planId)
        const originalLabel = button?.textContent || ''

        if (button) {
            button.disabled = true
            button.textContent = 'Updating...'
        }

        try {
            const response = await api.upgradeMembership(planId)
            showAlert(response.message || 'Membership updated successfully', 'success')
            renderMembership(response)
        } catch (error) {
            showAlert(error.message || 'Unable to update membership right now.', 'danger')
            if (button) {
                button.disabled = false
                button.textContent = originalLabel
            }
        }
    }

    planButtons.forEach((button) => {
        button.addEventListener('click', async () => {
            const planId = button.dataset.plan
            if (!planId || button.disabled || !membershipState) return

            const selectedPlan = (membershipState.plans || []).find((plan) => plan.id === planId)
            const monthlyPrice = Number(selectedPlan?.monthly_price || 0)

            if (monthlyPrice <= 0) {
                await activateFreePlan(planId)
                return
            }

            setMembershipPaymentDraft({
                context: 'membership',
                plan: planId,
                title: selectedPlan?.title || planId,
                monthly_price: monthlyPrice,
                description: selectedPlan?.description || '',
                benefits: selectedPlan?.benefits || [],
                requested_at: new Date().toISOString(),
            })

            window.location.href = `/payment.html?context=membership&plan=${encodeURIComponent(planId)}`
        })
    })

    try {
        await refreshMembership()
    } catch (error) {
        console.error('membership.js: failed to load membership data', error)
        showAlert(error.message || 'Unable to load membership details right now.', 'danger')
    }
})
