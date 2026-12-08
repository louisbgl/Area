import { writeFile } from 'node:fs/promises';
import openapiTS, { astToString, COMMENT_HEADER } from 'openapi-typescript';

const baseUrl = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8080';
const source = new URL('/openapi.json', baseUrl);
const types = await openapiTS(source);

await writeFile(
  new URL('../api/schema.d.ts', import.meta.url),
  COMMENT_HEADER + astToString(types),
);

console.log(`Generated api/schema.d.ts from ${source}`);
