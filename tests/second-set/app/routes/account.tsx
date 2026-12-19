import { db } from '../db.server';
export async function action({ request }: { request: Request }) {
  const form = await request.formData();
  await db.account.update({ where: { id: String(form.get('id')) }, data: { plan: String(form.get('plan')) } });
  return null;
}
