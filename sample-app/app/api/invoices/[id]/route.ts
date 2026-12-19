import { db } from '@/lib/db';
import { requireUser } from '@/lib/auth';

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;
  console.info('invoice opened', user.id);
  return Response.json(await db.invoice.findUnique({ where: { id } }));
}
