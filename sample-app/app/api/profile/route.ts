import { db } from '@/lib/db';
import { requireUser } from '@/lib/auth';

export async function PATCH(request: Request) {
  const user = await requireUser();
  const body = await request.json();
  await db.user.update({ where: { id: user.id }, data: body });
  return Response.json({ ok: true });
}
