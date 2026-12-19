import { db } from '@/lib/db';
import { requireUser } from '@/lib/auth';

export async function GET() {
  const user = await requireUser();
  if (user.role !== 'admin') return new Response('Forbidden', { status: 403 });
  return Response.json(await db.user.findMany({ select: { id: true, name: true } }));
}

export async function DELETE(request: Request) {
  if (request.headers.get('x-role') !== 'admin') return new Response('Forbidden', { status: 403 });
  const { id } = await request.json();
  await db.user.delete({ where: { id } });
  return new Response(null, { status: 204 });
}
