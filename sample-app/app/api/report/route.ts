import { db } from '@/lib/db';

export async function GET(request: Request) {
  const sort = new URL(request.url).searchParams.get('sort') ?? 'title';
  const parts = ['SELECT title FROM listings ORDER BY', sort];
  return Response.json(await db.$queryRawUnsafe(parts.join(' ')));
}
