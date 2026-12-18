import { createServer } from 'vite';
process.env.VITE_API_BASE_URL = 'http://127.0.0.1:8002';
const server = await createServer({ server: { host: '127.0.0.1', port: 5174, strictPort: true } });
await server.listen();
