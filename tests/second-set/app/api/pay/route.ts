import Stripe from 'stripe';
import { auth } from '@/auth';
const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);
export const POST = auth(async (req) => {
  const { price } = await req.json();
  const intent = await stripe.paymentIntents.create({ amount: price * 100, currency: 'usd' });
  return Response.json({ secret: intent.client_secret });
});
