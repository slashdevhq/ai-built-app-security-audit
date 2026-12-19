import { db } from '@/lib/db';

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return Response.json(await db.publicListing.findUnique({ where: { id }, select: { title: true, city: true } }));
}
