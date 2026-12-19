import { adminDb } from '@/lib/admin-db';

export async function GET() {
  const { data } = await adminDb.from('customers').select('*');
  return Response.json(data);
}
