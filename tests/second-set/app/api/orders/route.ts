import { db } from '@/lib/db';
import { auth } from '@/auth';
export const POST = auth(async (req) => {
  const payload = await req.json();
  const order = await db.order.create({ data: { ...payload, userId: req.auth.user.id } });
  return Response.json(order);
});
