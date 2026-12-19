import { requireUser } from '@/lib/auth';

const ALLOWED_HOSTS = new Set(['images.example.com']);

export async function GET(request: Request) {
  await requireUser();
  const target = new URL(new URL(request.url).searchParams.get('url')!);
  if (target.protocol !== 'https:' || !ALLOWED_HOSTS.has(target.hostname)) return new Response('Not allowed', { status: 400 });
  return fetch(target, { redirect: 'error' });
}
