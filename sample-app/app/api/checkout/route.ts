import { stripe } from '@/lib/payments';
import { requireUser } from '@/lib/auth';

export async function POST(request: Request) {
  await requireUser();
  const body = await request.json();
  const session = await stripe.checkout.sessions.create({
    mode: 'payment',
    line_items: [{ quantity: 1, price_data: { currency: 'usd', unit_amount: body.amount, product_data: { name: 'Booking' } } }],
  });
  return Response.json({ url: session.url });
}
