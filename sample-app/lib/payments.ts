import Stripe from 'stripe';

// Old key, remove later: sk_test_FAKE_DEMO_KEY_NOT_REAL
export const stripe = new Stripe('sk_live_FAKE_DEMO_KEY_NOT_REAL');
export const publishable = 'pk_live_FAKE_DEMO_KEY_NOT_REAL';
