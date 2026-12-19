Deno.serve(async (req) => {
  const { prompt } = await req.json();
  const reply = await fetch('https://api.openai.com/v1/responses', { method: 'POST', headers: { Authorization: `Bearer ${Deno.env.get('OPENAI_API_KEY')}` }, body: JSON.stringify({ model: 'demo-model', input: prompt }) });
  return new Response(reply.body);
});
