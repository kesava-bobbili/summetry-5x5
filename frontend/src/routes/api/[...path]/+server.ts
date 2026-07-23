import { error } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { env } from '$env/dynamic/private';

export const fallback: RequestHandler = async ({ request, params, fetch }) => {
  const backendBase = env.BACKEND_URL || 'http://127.0.0.1:8000';
  const backendUrl = `${backendBase}/api/${params.path}`;
  
  const headers = new Headers();
  request.headers.forEach((value, key) => {
    if (key.toLowerCase() !== 'host') {
      headers.set(key, value);
    }
  });

  const method = request.method;
  const body = ['GET', 'HEAD'].includes(method) ? undefined : await request.arrayBuffer();

  try {
    const res = await fetch(backendUrl, {
      method,
      headers,
      body,
      // @ts-ignore
      duplex: 'half'
    });

    return new Response(res.body, {
      status: res.status,
      headers: res.headers
    });
  } catch (err) {
    console.error(`Proxy error connecting to ${backendUrl}:`, err);
    throw error(502, 'Bad Gateway');
  }
};
