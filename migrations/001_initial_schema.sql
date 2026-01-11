-- Ownventory Database Schema
-- Initial migration with all tables, RLS policies, indexes, and seed data

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- SUBSCRIPTION SYSTEM TABLES
-- ============================================================================

-- Subscription Plans
CREATE TABLE subscription_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT UNIQUE NOT NULL,  -- 'free', 'pro'
    name TEXT NOT NULL,
    tagline TEXT,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Subscription Prices
CREATE TABLE subscription_prices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id UUID NOT NULL REFERENCES subscription_plans(id) ON DELETE CASCADE,
    unit_amount INTEGER NOT NULL,  -- in cents
    currency TEXT NOT NULL DEFAULT 'usd',
    interval TEXT NOT NULL CHECK (interval IN ('monthly', 'yearly')),
    stripe_price_id TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Features (entitlements system)
CREATE TABLE features (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    value_type TEXT NOT NULL CHECK (value_type IN ('boolean', 'integer', 'string')),
    unit TEXT,
    reset_period TEXT CHECK (reset_period IN ('daily', 'monthly', 'never')),
    default_value TEXT NOT NULL,
    category TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Plan Features (associates features with plans)
CREATE TABLE plan_features (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id UUID NOT NULL REFERENCES subscription_plans(id) ON DELETE CASCADE,
    feature_id UUID NOT NULL REFERENCES features(id) ON DELETE CASCADE,
    value TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(plan_id, feature_id)
);

-- User Feature Overrides (for custom user entitlements)
CREATE TABLE user_feature_overrides (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    feature_id UUID NOT NULL REFERENCES features(id) ON DELETE CASCADE,
    value TEXT NOT NULL,
    reason TEXT,
    granted_by UUID,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, feature_id)
);

-- ============================================================================
-- USER TABLES
-- ============================================================================

-- User Profiles (extends Supabase auth.users)
CREATE TABLE user_profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    name TEXT NOT NULL,
    avatar_url TEXT,
    provider TEXT NOT NULL DEFAULT 'email' CHECK (provider IN ('email', 'google', 'apple')),
    is_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ
);

-- User Settings
CREATE TABLE user_settings (
    user_id UUID PRIMARY KEY REFERENCES user_profiles(id) ON DELETE CASCADE,
    push_notifications BOOLEAN DEFAULT TRUE,
    email_notifications BOOLEAN DEFAULT TRUE,
    dark_mode BOOLEAN DEFAULT TRUE,
    biometric_enabled BOOLEAN DEFAULT FALSE,
    language TEXT DEFAULT 'en',
    timezone TEXT DEFAULT 'UTC',
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Subscriptions
CREATE TABLE subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    plan_id UUID NOT NULL REFERENCES subscription_plans(id),
    price_id UUID REFERENCES subscription_prices(id),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'canceled', 'past_due', 'trialing')),
    current_period_start TIMESTAMPTZ,
    current_period_end TIMESTAMPTZ,
    cancel_at_period_end BOOLEAN DEFAULT FALSE,
    stripe_subscription_id TEXT UNIQUE,
    stripe_customer_id TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================================
-- INVENTORY TABLES
-- ============================================================================

-- Households
CREATE TABLE households (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    owner_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Household Members
CREATE TABLE household_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    user_id UUID REFERENCES user_profiles(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    name TEXT,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'admin', 'member')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('active', 'pending')),
    invited_by UUID NOT NULL REFERENCES user_profiles(id),
    invite_token TEXT UNIQUE,
    joined_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(household_id, email)
);

-- Inventory Items
CREATE TABLE inventory_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    household_id UUID REFERENCES households(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Electronics', 'Furniture', 'Clothing', 'Appliances', 'Jewelry', 'Sports', 'Other')),
    purchase_date DATE NOT NULL,
    purchase_value DECIMAL(12,2) NOT NULL,
    currency TEXT DEFAULT 'USD',
    has_warranty BOOLEAN DEFAULT FALSE,
    warranty_expiration DATE,
    serial_number TEXT,
    item_photo_url TEXT NOT NULL,
    receipt_photo_url TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Inventory Shares (for public shareable links)
CREATE TABLE inventory_shares (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    share_token TEXT UNIQUE NOT NULL,
    include_values BOOLEAN DEFAULT TRUE,
    include_photos BOOLEAN DEFAULT TRUE,
    views_count INTEGER DEFAULT 0,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Usage Tracking (for daily/monthly usage stats)
CREATE TABLE usage_tracking (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    feature_code TEXT NOT NULL,
    usage_date DATE NOT NULL,
    usage_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, feature_code, usage_date)
);

-- ============================================================================
-- INDEXES
-- ============================================================================

-- Subscription indexes
CREATE INDEX idx_subscription_prices_plan_id ON subscription_prices(plan_id);
CREATE INDEX idx_plan_features_plan_id ON plan_features(plan_id);
CREATE INDEX idx_plan_features_feature_id ON plan_features(feature_id);
CREATE INDEX idx_user_feature_overrides_user_id ON user_feature_overrides(user_id);
CREATE INDEX idx_user_feature_overrides_feature_id ON user_feature_overrides(feature_id);

-- User indexes
CREATE INDEX idx_subscriptions_user_id ON subscriptions(user_id);
CREATE INDEX idx_subscriptions_plan_id ON subscriptions(plan_id);
CREATE INDEX idx_subscriptions_status ON subscriptions(status);
CREATE INDEX idx_subscriptions_stripe_subscription_id ON subscriptions(stripe_subscription_id);
CREATE INDEX idx_user_profiles_email ON user_profiles(email);

-- Household indexes
CREATE INDEX idx_household_members_household_id ON household_members(household_id);
CREATE INDEX idx_household_members_user_id ON household_members(user_id);
CREATE INDEX idx_household_members_email ON household_members(email);
CREATE INDEX idx_household_members_invite_token ON household_members(invite_token);
CREATE INDEX idx_households_owner_id ON households(owner_id);

-- Inventory indexes
CREATE INDEX idx_inventory_items_user_id ON inventory_items(user_id);
CREATE INDEX idx_inventory_items_household_id ON inventory_items(household_id);
CREATE INDEX idx_inventory_items_category ON inventory_items(category);
CREATE INDEX idx_inventory_items_purchase_date ON inventory_items(purchase_date);
CREATE INDEX idx_inventory_items_warranty_expiration ON inventory_items(warranty_expiration);
CREATE INDEX idx_inventory_shares_user_id ON inventory_shares(user_id);
CREATE INDEX idx_inventory_shares_share_token ON inventory_shares(share_token);
CREATE INDEX idx_usage_tracking_user_id ON usage_tracking(user_id);
CREATE INDEX idx_usage_tracking_feature_code ON usage_tracking(feature_code);
CREATE INDEX idx_usage_tracking_usage_date ON usage_tracking(usage_date);

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ============================================================================

-- Enable RLS on all tables
ALTER TABLE subscription_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscription_prices ENABLE ROW LEVEL SECURITY;
ALTER TABLE features ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_features ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_feature_overrides ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE households ENABLE ROW LEVEL SECURITY;
ALTER TABLE household_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_shares ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_tracking ENABLE ROW LEVEL SECURITY;

-- Subscription Plans: Public read access
CREATE POLICY "Subscription plans are viewable by everyone" ON subscription_plans
    FOR SELECT USING (is_active = TRUE);

-- Subscription Prices: Public read access for active plans
CREATE POLICY "Subscription prices are viewable by everyone" ON subscription_prices
    FOR SELECT USING (is_active = TRUE);

-- Features: Public read access
CREATE POLICY "Features are viewable by everyone" ON features
    FOR SELECT USING (is_active = TRUE);

-- Plan Features: Public read access
CREATE POLICY "Plan features are viewable by everyone" ON plan_features
    FOR SELECT USING (TRUE);

-- User Feature Overrides: Users can view their own overrides
CREATE POLICY "Users can view their own feature overrides" ON user_feature_overrides
    FOR SELECT USING (auth.uid() = user_id);

-- User Profiles: Users can view and update their own profile
CREATE POLICY "Users can view their own profile" ON user_profiles
    FOR SELECT USING (auth.uid() = id);

CREATE POLICY "Users can update their own profile" ON user_profiles
    FOR UPDATE USING (auth.uid() = id);

-- User Settings: Users can view and update their own settings
CREATE POLICY "Users can view their own settings" ON user_settings
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can update their own settings" ON user_settings
    FOR UPDATE USING (auth.uid() = user_id);

-- Subscriptions: Users can view their own subscriptions
CREATE POLICY "Users can view their own subscriptions" ON subscriptions
    FOR SELECT USING (auth.uid() = user_id);

-- Households: Users can view households they belong to
CREATE POLICY "Users can view households they belong to" ON households
    FOR SELECT USING (
        auth.uid() = owner_id OR
        EXISTS (
            SELECT 1 FROM household_members
            WHERE household_members.household_id = households.id
            AND household_members.user_id = auth.uid()
            AND household_members.status = 'active'
        )
    );

CREATE POLICY "Owners can update their households" ON households
    FOR UPDATE USING (auth.uid() = owner_id);

-- Household Members: Users can view members of their households
CREATE POLICY "Users can view members of their households" ON household_members
    FOR SELECT USING (
        auth.uid() = user_id OR
        EXISTS (
            SELECT 1 FROM household_members hm
            WHERE hm.household_id = household_members.household_id
            AND hm.user_id = auth.uid()
            AND hm.status = 'active'
        )
    );

-- Inventory Items: Users can view their own items and household items
CREATE POLICY "Users can view their own items" ON inventory_items
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can view household items" ON inventory_items
    FOR SELECT USING (
        household_id IS NOT NULL AND
        EXISTS (
            SELECT 1 FROM household_members
            WHERE household_members.household_id = inventory_items.household_id
            AND household_members.user_id = auth.uid()
            AND household_members.status = 'active'
        )
    );

CREATE POLICY "Users can insert their own items" ON inventory_items
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own items" ON inventory_items
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete their own items" ON inventory_items
    FOR DELETE USING (auth.uid() = user_id);

-- Inventory Shares: Public read access via share_token (handled by API)
-- Users can view their own shares
CREATE POLICY "Users can view their own shares" ON inventory_shares
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert their own shares" ON inventory_shares
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own shares" ON inventory_shares
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete their own shares" ON inventory_shares
    FOR DELETE USING (auth.uid() = user_id);

-- Usage Tracking: Users can view their own usage
CREATE POLICY "Users can view their own usage" ON usage_tracking
    FOR SELECT USING (auth.uid() = user_id);

-- ============================================================================
-- FUNCTIONS AND TRIGGERS
-- ============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Triggers for updated_at
CREATE TRIGGER update_subscription_plans_updated_at BEFORE UPDATE ON subscription_plans
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_subscription_prices_updated_at BEFORE UPDATE ON subscription_prices
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_features_updated_at BEFORE UPDATE ON features
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_feature_overrides_updated_at BEFORE UPDATE ON user_feature_overrides
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_profiles_updated_at BEFORE UPDATE ON user_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_settings_updated_at BEFORE UPDATE ON user_settings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_subscriptions_updated_at BEFORE UPDATE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_households_updated_at BEFORE UPDATE ON households
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_inventory_items_updated_at BEFORE UPDATE ON inventory_items
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- SEED DATA
-- ============================================================================

-- Insert Subscription Plans
INSERT INTO subscription_plans (code, name, tagline, description, sort_order) VALUES
    ('free', 'Free', 'Get started with essential features', 'Perfect for individuals getting started with inventory management', 0),
    ('pro', 'Pro', 'Unlock the full potential', 'Advanced features for power users and families', 1)
ON CONFLICT (code) DO NOTHING;

-- Insert Features
INSERT INTO features (code, name, description, value_type, unit, reset_period, default_value, category) VALUES
    ('item_limit', 'Item Limit', 'Maximum number of inventory items', 'integer', 'items', 'never', '25', 'limits'),
    ('cloud_backup', 'Cloud Backup', 'Cloud sync enabled', 'boolean', NULL, 'never', 'false', 'features'),
    ('export_pdf', 'PDF Export', 'Export inventory as PDF', 'boolean', NULL, 'never', 'false', 'features'),
    ('export_share', 'Share Links', 'Create shareable inventory links', 'boolean', NULL, 'never', 'false', 'features'),
    ('household_members', 'Household Members', 'Maximum household members', 'integer', 'members', 'never', '0', 'limits'),
    ('priority_support', 'Priority Support', 'Priority customer support access', 'boolean', NULL, 'never', 'false', 'support'),
    ('advanced_warranty_alerts', 'Advanced Warranty Alerts', 'Smart warranty reminders', 'boolean', NULL, 'never', 'false', 'features')
ON CONFLICT (code) DO NOTHING;

-- Insert Plan Features for Free Plan
INSERT INTO plan_features (plan_id, feature_id, value)
SELECT 
    sp.id as plan_id,
    f.id as feature_id,
    CASE f.code
        WHEN 'item_limit' THEN '25'
        WHEN 'cloud_backup' THEN 'false'
        WHEN 'export_pdf' THEN 'false'
        WHEN 'export_share' THEN 'false'
        WHEN 'household_members' THEN '0'
        WHEN 'priority_support' THEN 'false'
        WHEN 'advanced_warranty_alerts' THEN 'false'
    END as value
FROM subscription_plans sp
CROSS JOIN features f
WHERE sp.code = 'free'
ON CONFLICT (plan_id, feature_id) DO NOTHING;

-- Insert Plan Features for Pro Plan
INSERT INTO plan_features (plan_id, feature_id, value)
SELECT 
    sp.id as plan_id,
    f.id as feature_id,
    CASE f.code
        WHEN 'item_limit' THEN 'unlimited'
        WHEN 'cloud_backup' THEN 'true'
        WHEN 'export_pdf' THEN 'true'
        WHEN 'export_share' THEN 'true'
        WHEN 'household_members' THEN '5'
        WHEN 'priority_support' THEN 'true'
        WHEN 'advanced_warranty_alerts' THEN 'true'
    END as value
FROM subscription_plans sp
CROSS JOIN features f
WHERE sp.code = 'pro'
ON CONFLICT (plan_id, feature_id) DO NOTHING;
