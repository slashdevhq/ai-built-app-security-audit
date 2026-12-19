import OpenAI from 'openai';
import { requireUser } from '@/lib/auth';
import { ratelimit } from '@/lib/ratelimit';

const ai = new OpenAI();

export async function POST(request: Request) {
  const user = await requireUser();
  const { success } = await ratelimit.limit(user.id);
  if (!success) return new Response('Too many requests', { status: 429 });
  const { question } = await request.json();
  const result = await ai.responses.create({ model: 'demo-model', input: String(question).slice(0, 2000), max_output_tokens: 500 });
  return Response.json({ answer: result.output_text });
}
