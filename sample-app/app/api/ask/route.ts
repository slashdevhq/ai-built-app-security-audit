import OpenAI from 'openai';

const ai = new OpenAI();

export async function POST(request: Request) {
  const { question } = await request.json();
  const result = await ai.responses.create({ model: 'demo-model', input: question });
  return Response.json({ answer: result.output_text });
}
