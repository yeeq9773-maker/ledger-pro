/** @type {import('next').NextConfig} */
const nextConfig = {
  // FASTAPI_URL is injected at runtime via env var on Vercel
  env: {
    FASTAPI_URL: process.env.FASTAPI_URL,
  },
};

export default nextConfig;
