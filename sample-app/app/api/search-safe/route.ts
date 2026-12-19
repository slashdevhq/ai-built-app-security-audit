import { db } from '@/lib/db';

export async function GET(request: Request) {
  const term = new URL(request.url).searchParams.get('q') ?? '';
  const clean = /^[a-z ]+/i.exec(term)?.[0] ?? '';
  const rows = await db.$queryRaw`SELECT title FROM listings WHERE title = ${clean}`;
  return Response.json(rows);
}
