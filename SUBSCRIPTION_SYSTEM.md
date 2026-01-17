# Subscription & Billing System Documentation

## Overview
A comprehensive subscription system with three tiers: Free, Starter, and Premium. The system enforces access control based on plan type and handles payment-first account creation.

## Plan Structure

### Free Plan
- **Price**: $0/month
- **Features**:
  - 1 AI kitchen design (one-time use)
  - Basic design consultation
  - IP-based access control
- **Access Control**: IP-based blocking after first use
- **Limitations**: Cannot use more than once per IP address

### Starter Plan
- **Price**: $19.99/month
- **Features**:
  - 10 AI kitchen designs per month
  - Priority support
  - Multiple design styles
  - Image upload support
  - Design history access
  - Email support
- **Access Control**: Account-based, usage tracking
- **Billing**: Monthly recurring, automatic renewal

### Premium Plan
- **Price**: $39.99/month
- **Features**:
  - Unlimited AI kitchen designs
  - 24/7 Priority support
  - All design styles & materials
  - High-resolution exports
  - Design history & favorites
  - Advanced customization options
  - Early access to new features
  - Dedicated support channel
- **Access Control**: Account-based, unlimited usage
- **Billing**: Monthly recurring, automatic renewal

## Access Control Logic

### Free Plan (IP-Based)
1. User visits `/assistant` without authentication
2. System checks IP address in `FreeTrialUsage` table
3. If IP has used 0 times: Allow access, record usage
4. If IP has used 1+ times: Block access, show upgrade message
5. Usage is tracked per IP address, not per user

### Paid Plans (Account-Based)
1. User must be authenticated
2. System checks active subscription in `Subscription` table
3. Validates subscription status and expiration date
4. Tracks usage via `AuditLog` table (action: "ai_design_generated")
5. Enforces monthly limits based on plan type
6. Returns usage information (used/limit/remaining)

## Payment Flow

### Payment-First Account Creation
1. User selects plan on `/pricing` page
2. User clicks "Get Started" → redirects to `/subscribe?plan=starter&amount=19.99`
3. User completes PayPal payment (no account required)
4. Payment is verified via PayPal API
5. **If user doesn't exist:**
   - Create user account using PayPal email
   - Generate temporary password
   - Create subscription linked to account
   - Generate auth token and set cookie
6. **If user exists:**
   - Link subscription to existing account
   - Update subscription status
7. Redirect to `/account` page

### Recurring Payments
- All subscriptions are monthly
- Automatic renewal handled by PayPal subscriptions
- Next billing date stored in `Subscription.current_period_end`
- Failed payments: Subscription status changes to "past_due"
- Canceled subscriptions: Status changes to "canceled" at period end

## My Account Page (`/account`)

### Features
- View current subscription plan and status
- See usage statistics (designs used/remaining)
- View billing information (amount, next billing date)
- Upgrade to higher plan (takes effect immediately)
- Downgrade to lower plan (takes effect at period end)
- View plan features
- Account information

### Upgrade/Downgrade Logic

**Upgrade:**
- Takes effect immediately
- Cancels current subscription
- Creates new subscription with higher plan
- User gains access to new features right away

**Downgrade:**
- Takes effect at end of current billing period
- Current subscription marked with `cancel_at_period_end = True`
- New subscription created with `status = "pending"`
- User keeps current plan features until period ends

## Database Models

### Subscription Model
```python
- id: Primary key
- user_id: Foreign key to User
- plan_type: free, starter, premium
- status: active, canceled, expired, past_due
- amount: Monthly price
- billing_cycle: monthly
- current_period_start: Start of billing period
- current_period_end: End of billing period (next billing date)
- cancel_at_period_end: Boolean flag for downgrades
- paypal_subscription_id: For recurring payment tracking
```

### FreeTrialUsage Model
```python
- id: Primary key
- ip_address: Unique IP address
- used_count: Number of times used (max 1 for free)
- first_used_at: First usage timestamp
- last_used_at: Last usage timestamp
- blocked: Boolean flag
- blocked_at: When IP was blocked
```

### User Model Updates
```python
- subscription_plan: Current plan type
- subscription_status: active, canceled, expired, past_due
- subscription_expires_at: When subscription expires
- paypal_subscription_id: For recurring payments
```

## API Endpoints

### `/api/assistant/generate` (POST)
- **Access Control**: 
  - Free: IP-based, 1 use limit
  - Paid: Account-based, plan limits
- **Returns**: Generated images or error with upgrade message

### `/api/subscribe/pricing` (GET)
- **Returns**: All plan features and pricing

### `/api/subscribe/verify-upgrade` (POST)
- **Flow**: Payment verification → Account creation (if needed) → Subscription creation
- **Returns**: Success status, auth token (for new users)

### `/account` (GET)
- **Requires**: Authentication
- **Returns**: My Account page with subscription management

### `/account/upgrade` (POST)
- **Requires**: Authentication
- **Params**: `plan_type` (starter/premium)
- **Effect**: Immediate upgrade

### `/account/downgrade` (POST)
- **Requires**: Authentication
- **Params**: `plan_type` (free/starter)
- **Effect**: Downgrade at period end

### `/pricing` (GET)
- **Public**: Yes
- **Returns**: Pricing page with all plans

### `/subscribe` (GET)
- **Public**: Yes (payment-first flow)
- **Params**: `plan`, `amount`
- **Returns**: Subscribe page with PayPal integration

## Edge Cases Handled

1. **Expired Subscription**: Status changes to "expired", access denied
2. **Failed Payment**: Status changes to "past_due", access may be limited
3. **Canceled Subscription**: Access until period end, then moved to free
4. **Duplicate Payment**: Detected and rejected
5. **IP Already Used**: Free plan blocked, upgrade required
6. **Usage Limit Reached**: Access denied, upgrade message shown
7. **Account Creation Failure**: Payment refunded, error logged

## Security Features

1. **Payment Verification**: All payments verified via PayPal API
2. **Duplicate Prevention**: Payment IDs are unique
3. **IP Tracking**: Free plan uses IP-based blocking
4. **Audit Logging**: All actions logged for security
5. **Token-based Auth**: Secure JWT tokens for authentication
6. **Subscription Validation**: Checks status and expiration on every request

## Conversion Optimization

1. **Clear Feature Comparison**: Side-by-side plan comparison
2. **Most Popular Badge**: Starter plan highlighted
3. **Value Proposition**: Clear benefits for each tier
4. **Easy Upgrade Path**: One-click upgrades from account page
5. **Payment-First Flow**: Reduces friction for new users
6. **Usage Visibility**: Shows remaining designs to encourage upgrades

## Next Steps for Recurring Payments

To implement full recurring payments with PayPal:
1. Set up PayPal Subscription API
2. Create subscription on initial payment
3. Handle webhook events (payment.succeeded, payment.failed)
4. Update subscription status based on webhook events
5. Implement retry logic for failed payments
