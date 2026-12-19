import { requireUser } from '@/lib/auth';

export async function GET(request: Request) {
  await requireUser();
  const target = new URL(request.url).searchParams.get('url');
  const page = await fetch(target!);
  return new Response(await page.text());
}
