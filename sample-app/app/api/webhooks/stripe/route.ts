import { db } from '@/lib/db';

export async function POST(request: Request) {
  const event = await request.json();
  if (event.type === 'checkout.session.completed') {
    await db.order.update({ where: { sessionId: event.data.object.id }, data: { paid: true } });
  }
  return Response.json({ received: true });
}
