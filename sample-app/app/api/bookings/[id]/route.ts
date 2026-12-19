import { db } from '@/lib/db';
import { requireUser } from '@/lib/auth';

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const { id } = await params;
  return Response.json(await db.booking.findUnique({ where: { id } }));
}

export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;
  await db.booking.deleteMany({ where: { id, userId: user.id } });
  return new Response(null, { status: 204 });
}
