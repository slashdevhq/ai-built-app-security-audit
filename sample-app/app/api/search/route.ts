import { db } from '@/lib/db';

export async function GET(request: Request) {
  const term = new URL(request.url).searchParams.get('q') ?? '';
  const rows = await db.$queryRawUnsafe(`SELECT title FROM listings WHERE title LIKE '%${term}%'`);
  return Response.json(rows);
}
