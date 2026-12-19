import { stripe } from '@/lib/payments';
import { db } from '@/lib/db';

export async function POST(request: Request) {
  const payload = await request.text();
  const signature = request.headers.get('stripe-signature')!;
  const event = stripe.webhooks.constructEvent(payload, signature, process.env.STRIPE_WEBHOOK_SECRET!);
  await db.event.create({ data: { id: event.id, type: event.type } });
  return Response.json({ received: true });
}
