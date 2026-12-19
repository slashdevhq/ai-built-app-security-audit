import { Hono } from 'hono';
import { db, files, documents } from './db';
import { eq } from 'drizzle-orm';
import { getUser } from './auth';
const app = new Hono();

app.get('/files/:id', async (c) => {
  const user = await getUser(c);
  const row = await db.select().from(files).where(eq(files.id, c.req.param('id')));
  return c.json(row);
});

app.get('/documents/:id', async (c) => {
  const user = await getUser(c);
  const row = await db.query.documents.findFirst({ where: (d, { and, eq }) => and(eq(d.id, c.req.param('id')), eq(d.ownerId, user.id)) });
  return c.json(row);
});

app.delete('/admin/users/:id', async (c) => {
  await db.delete(files).where(eq(files.userId, c.req.param('id')));
  return c.json({ ok: true });
});

app.post('/webhooks/payments', async (c) => {
  const event = await c.req.json();
  await db.insert(files).values({ name: event.id });
  return c.json({ ok: true });
});
